package com.rohslaw.voicekeyboard;

import android.Manifest;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.inputmethodservice.InputMethodService;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.text.InputType;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputConnection;
import android.view.inputmethod.InputMethodManager;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.List;

/**
 * 말로 쓰는 키보드: 천지인·쿼티 한글 자판, 영문·숫자·기호 자판, 음성 입력을 한 키보드에 담는다.
 * 스페이스바를 왼쪽→오른쪽으로 밀면 한/영, 오른쪽→왼쪽으로 밀면 말하기.
 */
public class VoiceKeyboardService extends InputMethodService implements RecognitionListener {

    private static final long IDLE_LIMIT_MS = 60_000L;
    private static final long FINISH_WAIT_MS = 2_000L;
    private static final long PUNCT_CYCLE_MS = 1_000L;
    /** 말을 시작하기 전에는 조금 더 기다린다. */
    private static final long FIRST_WORD_WAIT_MS = 8_000L;

    private static final int LANG_KO = 0, LANG_EN = 1;
    private static final int PAGE_LETTERS = 0, PAGE_SYM1 = 1, PAGE_SYM2 = 2;
    private static final String CJI_PUNCT = ".,?!";

    private final Handler handler = new Handler(Looper.getMainLooper());

    // ── 화면
    private LinearLayout keysArea;
    private TextView statusView;
    private HorizontalScrollView phraseScroll;
    private LinearLayout phraseRow;
    private View micKey;
    private View stripMiddle;
    private View gearKey;
    private LinearLayout numberRow;
    private boolean numbersOnTop;
    private boolean statusShowing;
    private ImageView micIcon;
    private TextView spaceKey;

    // ── 자판 상태
    private int lang = LANG_KO;
    private int page = PAGE_LETTERS;
    private int shift; // 0 끔, 1 한 번, 2 고정
    private long lastShiftTap;
    private boolean cjiLayout = true;
    private boolean spaceOnce;
    private boolean haptic = true;

    // ── 한글 조합 (지금 조합 중인 자모들)
    private static final class Elem {
        char c;
        String strokes; // 천지인 모음 획
        int key = -1;   // 천지인 자음 키 번호
        int cycle;

        Elem(char c) {
            this.c = c;
        }
    }

    private final List<Elem> seq = new ArrayList<>();
    private String lastAction = "";
    private long lastPunctAt;
    /** 키보드가 마지막으로 글자를 바꾼 때. 이 직후에 오는 커서 알림은 키보드 자신이 바꾼 것이다. */
    private long lastEditAt;
    private int punctIndex;

    // ── 음성 인식
    private SpeechRecognizer recognizer;
    private boolean wantListening;
    private boolean sessionActive;
    private boolean composingVoice;
    private boolean segNeedSpace;
    private String lastPartial = "";
    private long lastHeardAt;
    private int errorStreak;
    private List<String[]> dict = new ArrayList<>();
    private boolean punct = true;
    private boolean continuous = true;
    private int silenceMs = 2000;
    private boolean heardAny;
    private boolean speaking;

    /** 말이 정해진 시간 동안 멈추면 마이크를 끈다. */
    private final Runnable silenceCheck = new Runnable() {
        @Override
        public void run() {
            if (!wantListening) return;
            long quiet = SystemClock.elapsedRealtime() - lastHeardAt;
            long limit = heardAny ? silenceMs : Math.max(silenceMs, FIRST_WORD_WAIT_MS);
            if (silenceMs > 0 && !speaking && quiet >= limit) {
                userStop();
                return;
            }
            handler.postDelayed(this, 200);
        }
    };

    private final Runnable startRunnable = new Runnable() {
        @Override
        public void run() {
            startSession();
        }
    };

    private final Runnable finishFallback = new Runnable() {
        @Override
        public void run() {
            if (sessionActive) {
                if (composingVoice) commitFinal(lastPartial);
                cancelSession();
            }
            showIdle(null);
        }
    };

    private final Runnable backspaceRepeat = new Runnable() {
        @Override
        public void run() {
            backspace();
            handler.postDelayed(this, 60);
        }
    };

    private final Runnable clearStatus = new Runnable() {
        @Override
        public void run() {
            if (!wantListening && !sessionActive) showPhrases();
        }
    };

    // ───────────────────────── 생명주기 ─────────────────────────

    @Override
    public View onCreateInputView() {
        loadPrefs();
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(getColor(R.color.kb_bg));
        root.setPadding(dp(3), dp(2), dp(3), dp(4));

        root.addView(buildStrip(), new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(44)));
        keysArea = new LinearLayout(this);
        keysArea.setOrientation(LinearLayout.VERTICAL);
        root.addView(keysArea, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(54) * 4));
        buildKeys();
        showIdle(null);
        return root;
    }

    @Override
    public void onStartInputView(EditorInfo info, boolean restarting) {
        super.onStartInputView(info, restarting);
        loadPrefs();
        seq.clear();
        lastAction = "";
        shift = 0;
        int cls = info == null ? 0 : info.inputType & InputType.TYPE_MASK_CLASS;
        if (cls == InputType.TYPE_CLASS_NUMBER || cls == InputType.TYPE_CLASS_PHONE
                || cls == InputType.TYPE_CLASS_DATETIME) {
            page = PAGE_SYM1;
        } else if (!restarting) {
            page = PAGE_LETTERS;
            lang = Store.getLang(this);
        }
        if (keysArea != null) {
            buildKeys();
            buildPhraseRow();
            applyTopRow();
            if (!wantListening) showIdle(null);
        }
    }

    @Override
    public void onFinishInputView(boolean finishingInput) {
        hardStop();
        commitAll();
        super.onFinishInputView(finishingInput);
    }

    @Override
    public void onDestroy() {
        hardStop();
        destroyRecognizer();
        super.onDestroy();
    }

    @Override
    public boolean onEvaluateFullscreenMode() {
        return false;
    }

    @Override
    public void onUpdateSelection(int oldSelStart, int oldSelEnd, int newSelStart, int newSelEnd,
                                  int candidatesStart, int candidatesEnd) {
        super.onUpdateSelection(oldSelStart, oldSelEnd, newSelStart, newSelEnd, candidatesStart, candidatesEnd);
        // 손가락으로 커서를 옮기면 조합 중이던 글자를 확정한다.
        // 키보드가 방금 글자를 바꾼 직후의 알림은 늦게 도착한 것일 수 있어 무시한다
        // (이를 손가락 이동으로 잘못 알면 조합이 끊겨 '이ㅆ', 'ㅇㅣ'처럼 글자가 떨어진다).
        if (SystemClock.uptimeMillis() - lastEditAt < 500) return;
        if (!seq.isEmpty() && (newSelStart != candidatesEnd || newSelEnd != candidatesEnd)) {
            seq.clear();
            lastAction = "";
            InputConnection ic = getCurrentInputConnection();
            if (ic != null) ic.finishComposingText();
        }
    }

    private void loadPrefs() {
        cjiLayout = !"qwerty".equals(Store.getKoLayout(this));
        spaceOnce = Store.isSpaceOnce(this);
        haptic = Store.isHaptic(this);
        numbersOnTop = "numbers".equals(Store.getTopRow(this));
        dict = Store.getList(this, Store.DICT);
        punct = Store.isPunct(this);
        continuous = Store.isContinuous(this);
        silenceMs = Store.getSilenceMs(this);
    }

    // ───────────────────────── 위 줄: 마이크·문구·상태·설정 ─────────────────────────

    private View buildStrip() {
        LinearLayout strip = new LinearLayout(this);
        strip.setOrientation(LinearLayout.HORIZONTAL);
        strip.setGravity(Gravity.CENTER_VERTICAL);

        LinearLayout mic = new LinearLayout(this);
        mic.setGravity(Gravity.CENTER);
        micIcon = new ImageView(this);
        micIcon.setImageResource(R.drawable.ic_mic);
        micIcon.setColorFilter(getColor(R.color.kb_on_accent));
        mic.addView(micIcon, new LinearLayout.LayoutParams(dp(22), dp(22)));
        mic.setContentDescription("말하기");
        mic.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                tap(v);
                toggleMic();
            }
        });
        micKey = mic;
        strip.addView(mic, new LinearLayout.LayoutParams(dp(52), LinearLayout.LayoutParams.MATCH_PARENT));

        LinearLayout middle = new LinearLayout(this);
        middle.setGravity(Gravity.CENTER_VERTICAL);
        phraseScroll = new HorizontalScrollView(this);
        phraseScroll.setHorizontalScrollBarEnabled(false);
        phraseScroll.setOverScrollMode(View.OVER_SCROLL_NEVER);
        phraseRow = new LinearLayout(this);
        phraseRow.setOrientation(LinearLayout.HORIZONTAL);
        phraseScroll.addView(phraseRow, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.MATCH_PARENT));
        middle.addView(phraseScroll, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.MATCH_PARENT));
        statusView = new TextView(this);
        statusView.setTextColor(getColor(R.color.kb_text));
        statusView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        statusView.setSingleLine(true);
        statusView.setEllipsize(TextUtils.TruncateAt.START);
        statusView.setGravity(Gravity.CENTER_VERTICAL);
        statusView.setPadding(dp(8), 0, dp(8), 0);
        statusView.setVisibility(View.GONE);
        middle.addView(statusView, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.MATCH_PARENT));
        strip.addView(middle, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1f));
        stripMiddle = middle;

        TextView gear = new TextView(this);
        gear.setText("⚙");
        gear.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
        gear.setTextColor(getColor(R.color.kb_text_sub));
        gear.setGravity(Gravity.CENTER);
        gear.setBackgroundResource(R.drawable.key_func_bg);
        gear.setContentDescription("설정");
        gear.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                tap(v);
                openSettings();
            }
        });
        gear.setOnLongClickListener(new View.OnLongClickListener() {
            @Override
            public boolean onLongClick(View v) {
                InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
                if (imm != null) imm.showInputMethodPicker();
                return true;
            }
        });
        strip.addView(gear, new LinearLayout.LayoutParams(dp(52), LinearLayout.LayoutParams.MATCH_PARENT));
        gearKey = gear;

        // 숫자 줄: 설정에서 '숫자'를 고르면 위 줄 전체가 1~0 키가 된다.
        numberRow = new LinearLayout(this);
        numberRow.setOrientation(LinearLayout.HORIZONTAL);
        for (char c : "1234567890".toCharArray()) {
            TextView k = new TextView(this);
            final String digit = String.valueOf(c);
            k.setText(digit);
            k.setGravity(Gravity.CENTER);
            k.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
            k.setTextColor(getColor(R.color.kb_text));
            k.setBackgroundResource(R.drawable.key_bg);
            k.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    tap(v);
                    onKey("t:" + digit);
                }
            });
            numberRow.addView(k, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1f));
        }
        strip.addView(numberRow, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1f));

        buildPhraseRow();
        applyTopRow();
        updateMic();
        return strip;
    }

    private void buildPhraseRow() {
        if (phraseRow == null) return;
        phraseRow.removeAllViews();
        List<String[]> phrases = Store.getList(this, Store.PHRASES);
        if (phrases.isEmpty()) {
            phraseRow.addView(chip("설정에서 자주 쓰는 문구를 등록하세요", new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    openSettings();
                }
            }));
            return;
        }
        for (final String[] p : phrases) {
            String title = p[0].trim().isEmpty() ? p[1] : p[0];
            phraseRow.addView(chip(title, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    tap(v);
                    beforeKey();
                    commitAll();
                    InputConnection ic = getCurrentInputConnection();
                    if (ic != null) ic.commitText(p[1], 1);
                }
            }));
        }
    }

    private TextView chip(String title, View.OnClickListener listener) {
        TextView chip = new TextView(this);
        chip.setText(title);
        chip.setSingleLine(true);
        chip.setMaxEms(10);
        chip.setEllipsize(TextUtils.TruncateAt.END);
        chip.setGravity(Gravity.CENTER);
        chip.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        chip.setTextColor(getColor(R.color.kb_text));
        chip.setBackgroundResource(R.drawable.key_bg);
        chip.setPadding(dp(16), 0, dp(16), 0);
        chip.setMinWidth(dp(64));
        chip.setLayoutParams(new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.MATCH_PARENT));
        chip.setOnClickListener(listener);
        return chip;
    }

    /** 위 줄 모양: 숫자 줄이면 1~0만 보이고, 말하는 중이나 안내가 있을 때만 마이크·상태·설정이 보인다. */
    private void applyTopRow() {
        if (numberRow == null) return;
        boolean digits = numbersOnTop && !statusShowing;
        numberRow.setVisibility(digits ? View.VISIBLE : View.GONE);
        int other = digits ? View.GONE : View.VISIBLE;
        micKey.setVisibility(other);
        stripMiddle.setVisibility(other);
        gearKey.setVisibility(other);
    }

    private void setStatus(CharSequence text) {
        if (statusView == null) return;
        statusShowing = true;
        applyTopRow();
        handler.removeCallbacks(clearStatus);
        statusView.setText(text);
        statusView.setVisibility(View.VISIBLE);
        phraseScroll.setVisibility(View.GONE);
    }

    private void showPhrases() {
        if (statusView == null) return;
        statusShowing = false;
        applyTopRow();
        statusView.setVisibility(View.GONE);
        phraseScroll.setVisibility(View.VISIBLE);
    }

    private void showIdle(String message) {
        updateMic();
        if (message != null) {
            setStatus(message);
            handler.postDelayed(clearStatus, 3000);
        } else {
            showPhrases();
        }
    }

    private void updateMic() {
        if (micKey == null) return;
        micKey.setBackgroundResource(wantListening ? R.drawable.key_mic_on : R.drawable.key_mic);
        if (!wantListening) {
            micIcon.setScaleX(1f);
            micIcon.setScaleY(1f);
        }
    }

    // ───────────────────────── 자판 ─────────────────────────

    private void buildKeys() {
        if (keysArea == null) return;
        keysArea.removeAllViews();
        spaceKey = null;
        if (page == PAGE_SYM1) {
            symbolsPage1();
        } else if (page == PAGE_SYM2) {
            symbolsPage2();
        } else if (lang == LANG_KO && cjiLayout) {
            cheonjiin();
        } else if (lang == LANG_KO) {
            koreanQwerty();
        } else {
            englishQwerty();
        }
    }

    private LinearLayout row() {
        LinearLayout r = new LinearLayout(this);
        r.setOrientation(LinearLayout.HORIZONTAL);
        keysArea.addView(r, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));
        return r;
    }

    private TextView key(LinearLayout r, String label, float weight, boolean func, final String action) {
        TextView k = new TextView(this);
        k.setText(label);
        k.setGravity(Gravity.CENTER);
        k.setTextColor(getColor(R.color.kb_text));
        k.setTextSize(TypedValue.COMPLEX_UNIT_SP, func ? 15 : (label.length() > 1 ? 19 : 22));
        k.setBackgroundResource(func ? R.drawable.key_func_bg : R.drawable.key_bg);
        k.setMaxLines(2);
        k.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                tap(v);
                onKey(action);
            }
        });
        r.addView(k, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, weight));
        return k;
    }

    private void backspaceKey(LinearLayout r, float weight) {
        TextView k = key(r, "⌫", weight, true, "del");
        k.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
        k.setOnClickListener(null);
        k.setOnTouchListener(new View.OnTouchListener() {
            @Override
            public boolean onTouch(View v, MotionEvent e) {
                switch (e.getActionMasked()) {
                    case MotionEvent.ACTION_DOWN:
                        v.setPressed(true);
                        tap(v);
                        beforeKey();
                        backspace();
                        handler.postDelayed(backspaceRepeat, 400);
                        return true;
                    case MotionEvent.ACTION_UP:
                    case MotionEvent.ACTION_CANCEL:
                        v.setPressed(false);
                        handler.removeCallbacks(backspaceRepeat);
                        return true;
                    default:
                        return true;
                }
            }
        });
    }

    private void enterKey(LinearLayout r, float weight) {
        key(r, enterLabel(), weight, true, "enter");
    }

    private void spaceBar(LinearLayout r, float weight) {
        final String label = spaceLabel();
        final TextView k = key(r, label, weight, false, "space");
        k.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        k.setTextColor(getColor(R.color.kb_text_sub));
        k.setOnClickListener(null);
        final float threshold = dp(36);
        k.setOnTouchListener(new View.OnTouchListener() {
            float downX;

            @Override
            public boolean onTouch(View v, MotionEvent e) {
                switch (e.getActionMasked()) {
                    case MotionEvent.ACTION_DOWN:
                        downX = e.getRawX();
                        v.setPressed(true);
                        tap(v);
                        return true;
                    case MotionEvent.ACTION_MOVE: {
                        float dx = e.getRawX() - downX;
                        if (dx > threshold) {
                            k.setText(lang == LANG_KO ? "English 로 바꾸기 ▶" : "한국어로 바꾸기 ▶");
                        } else if (dx < -threshold) {
                            k.setText(wantListening ? "◀ 말하기 멈추기" : "◀ 말하기");
                        } else {
                            k.setText(label);
                        }
                        return true;
                    }
                    case MotionEvent.ACTION_UP: {
                        v.setPressed(false);
                        float dx = e.getRawX() - downX;
                        k.setText(label);
                        if (dx > threshold) {
                            v.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);
                            toggleLang();
                        } else if (dx < -threshold) {
                            v.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);
                            commitAll();
                            toggleMic();
                        } else {
                            onKey("space");
                        }
                        return true;
                    }
                    case MotionEvent.ACTION_CANCEL:
                        v.setPressed(false);
                        k.setText(label);
                        return true;
                    default:
                        return true;
                }
            }
        });
        spaceKey = k;
    }

    private String spaceLabel() {
        return "◀말하기   " + (lang == LANG_KO ? "한국어" : "English") + "   한/영▶";
    }

    private String enterLabel() {
        EditorInfo info = getCurrentInputEditorInfo();
        switch (enterAction(info)) {
            case EditorInfo.IME_ACTION_SEND: return "보내기";
            case EditorInfo.IME_ACTION_SEARCH: return "검색";
            case EditorInfo.IME_ACTION_GO: return "이동";
            case EditorInfo.IME_ACTION_NEXT: return "다음";
            case EditorInfo.IME_ACTION_DONE: return "완료";
            default: return "↵";
        }
    }

    private int enterAction(EditorInfo info) {
        if (info == null) return EditorInfo.IME_ACTION_NONE;
        if ((info.imeOptions & EditorInfo.IME_FLAG_NO_ENTER_ACTION) != 0) return EditorInfo.IME_ACTION_NONE;
        if ((info.inputType & InputType.TYPE_TEXT_FLAG_MULTI_LINE) != 0) return EditorInfo.IME_ACTION_NONE;
        int action = info.imeOptions & EditorInfo.IME_MASK_ACTION;
        if (action == EditorInfo.IME_ACTION_UNSPECIFIED) return EditorInfo.IME_ACTION_NONE;
        return action;
    }

    private void cheonjiin() {
        LinearLayout r1 = row();
        key(r1, "ㅣ", 1, false, "st:I");
        key(r1, "ㆍ", 1, false, "st:A");
        key(r1, "ㅡ", 1, false, "st:U");
        backspaceKey(r1, 1);
        LinearLayout r2 = row();
        key(r2, "ㄱㅋ", 1, false, "cji:0");
        key(r2, "ㄴㄹ", 1, false, "cji:1");
        key(r2, "ㄷㅌ", 1, false, "cji:2");
        enterKey(r2, 1);
        LinearLayout r3 = row();
        key(r3, "ㅂㅍ", 1, false, "cji:3");
        key(r3, "ㅅㅎ", 1, false, "cji:4");
        key(r3, "ㅈㅊ", 1, false, "cji:5");
        key(r3, ".,?!", 1, false, "punct");
        LinearLayout r4 = row();
        key(r4, "!#1", 1, true, "sym");
        key(r4, "ㅇㅁ", 1, false, "cji:6");
        spaceBar(r4, 2);
    }

    private void koreanQwerty() {
        boolean s = shift > 0;
        letterRow(s ? "ㅃㅉㄸㄲㅆㅛㅕㅑㅒㅖ" : "ㅂㅈㄷㄱㅅㅛㅕㅑㅐㅔ", 0);
        letterRow("ㅁㄴㅇㄹㅎㅗㅓㅏㅣ", 0.5f);
        LinearLayout r3 = row();
        key(r3, shift == 2 ? "⇪" : "⇧", 1.5f, true, "shift").setTextColor(
                getColor(shift > 0 ? R.color.kb_accent : R.color.kb_text));
        for (char c : "ㅋㅌㅊㅍㅠㅜㅡ".toCharArray()) key(r3, String.valueOf(c), 1, false, "k:" + c);
        backspaceKey(r3, 1.5f);
        bottomRow();
    }

    private void englishQwerty() {
        boolean up = shift > 0;
        letterRow(up ? "QWERTYUIOP" : "qwertyuiop", 0);
        letterRow(up ? "ASDFGHJKL" : "asdfghjkl", 0.5f);
        LinearLayout r3 = row();
        key(r3, shift == 2 ? "⇪" : "⇧", 1.5f, true, "shift").setTextColor(
                getColor(shift > 0 ? R.color.kb_accent : R.color.kb_text));
        for (char c : (up ? "ZXCVBNM" : "zxcvbnm").toCharArray()) key(r3, String.valueOf(c), 1, false, "e:" + c);
        backspaceKey(r3, 1.5f);
        bottomRow();
    }

    /** 글자 한 줄. 양옆 여백(side)을 두어 윗줄과 칸이 반 칸씩 엇갈리게 한다. */
    private void letterRow(String letters, float side) {
        LinearLayout r = row();
        if (side > 0) r.addView(new View(this), new LinearLayout.LayoutParams(0, 1, side));
        String prefix = lang == LANG_KO ? "k:" : "e:";
        for (char c : letters.toCharArray()) key(r, String.valueOf(c), 1, false, prefix + c);
        if (side > 0) r.addView(new View(this), new LinearLayout.LayoutParams(0, 1, side));
    }

    private void bottomRow() {
        LinearLayout r4 = row();
        key(r4, "!#1", 1.5f, true, "sym");
        key(r4, ",", 1, false, "t:,");
        spaceBar(r4, 5);
        key(r4, ".", 1, false, "t:.");
        enterKey(r4, 1.5f);
    }

    private void symbolsPage1() {
        textRow("1234567890");
        textRow("@#₩%&*-+()");
        LinearLayout r3 = row();
        key(r3, "1/2", 1.5f, true, "page2");
        for (char c : "!\"':;/?".toCharArray()) key(r3, String.valueOf(c), 1, false, "t:" + c);
        backspaceKey(r3, 1.5f);
        symbolsBottom();
    }

    private void symbolsPage2() {
        textRow("~`|•√π÷×¶∆");
        textRow("£¥€$^°={}\\");
        LinearLayout r3 = row();
        key(r3, "2/2", 1.5f, true, "page1");
        for (char c : "_[]<>♡…".toCharArray()) key(r3, String.valueOf(c), 1, false, "t:" + c);
        backspaceKey(r3, 1.5f);
        symbolsBottom();
    }

    private void textRow(String chars) {
        LinearLayout r = row();
        for (char c : chars.toCharArray()) key(r, String.valueOf(c), 1, false, "t:" + c);
    }

    private void symbolsBottom() {
        LinearLayout r4 = row();
        key(r4, lang == LANG_KO ? "가" : "ABC", 1.5f, true, "letters");
        key(r4, ",", 1, false, "t:,");
        spaceBar(r4, 5);
        key(r4, ".", 1, false, "t:.");
        enterKey(r4, 1.5f);
    }

    // ───────────────────────── 키 처리 ─────────────────────────

    private void tap(View v) {
        if (haptic) v.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);
    }

    /** 말하는 중에 키를 누르면, 말하던 구간을 확정하고 인식을 새로 시작한다 (글자 중복 방지). */
    private void beforeKey() {
        if (!composingVoice) return;
        commitFinal(lastPartial);
        if (sessionActive) {
            cancelSession();
            if (wantListening) handler.postDelayed(startRunnable, 200);
        }
    }

    private void onKey(String action) {
        beforeKey();
        InputConnection ic = getCurrentInputConnection();
        if (action.startsWith("st:")) {
            cjiStroke(action.charAt(3));
        } else if (action.startsWith("cji:")) {
            cjiConsonant(action.charAt(4) - '0');
        } else if (action.startsWith("k:")) {
            seq.add(new Elem(action.charAt(2)));
            lastAction = action;
            render();
            releaseShift();
        } else if (action.startsWith("e:")) {
            commitAll();
            if (ic != null) ic.commitText(action.substring(2), 1);
            releaseShift();
        } else if (action.startsWith("t:")) {
            commitAll();
            if (ic != null) ic.commitText(action.substring(2), 1);
        } else {
            switch (action) {
                case "space":
                    if (lang == LANG_KO && cjiLayout && page == PAGE_LETTERS && !seq.isEmpty() && !spaceOnce) {
                        commitAll(); // 천지인: 글자 뒤 첫 띄어쓰기는 글자 확정
                    } else {
                        commitAll();
                        if (ic != null) ic.commitText(" ", 1);
                    }
                    break;
                case "enter":
                    commitAll();
                    int act = enterAction(getCurrentInputEditorInfo());
                    if (act != EditorInfo.IME_ACTION_NONE && ic != null) {
                        ic.performEditorAction(act);
                    } else {
                        sendKeyChar('\n');
                    }
                    break;
                case "punct":
                    cjiPunct();
                    break;
                case "shift":
                    long now = SystemClock.uptimeMillis();
                    if (shift == 0) {
                        shift = 1;
                    } else if (shift == 1 && now - lastShiftTap < 400) {
                        shift = 2;
                    } else {
                        shift = 0;
                    }
                    lastShiftTap = now;
                    buildKeys();
                    break;
                case "sym":
                    commitAll();
                    page = PAGE_SYM1;
                    buildKeys();
                    break;
                case "page1":
                    page = PAGE_SYM1;
                    buildKeys();
                    break;
                case "page2":
                    page = PAGE_SYM2;
                    buildKeys();
                    break;
                case "letters":
                    page = PAGE_LETTERS;
                    buildKeys();
                    break;
                default:
                    break;
            }
            if (!"punct".equals(action)) lastAction = action;
        }
    }

    private void releaseShift() {
        if (shift == 1) {
            shift = 0;
            buildKeys();
        }
    }

    private void toggleLang() {
        commitAll();
        lang = lang == LANG_KO ? LANG_EN : LANG_KO;
        Store.setLang(this, lang);
        page = PAGE_LETTERS;
        shift = 0;
        buildKeys();
    }

    private void cjiConsonant(int keyIndex) {
        String chars = Hangul.CJI_CONSONANTS[keyIndex];
        Elem last = seq.isEmpty() ? null : seq.get(seq.size() - 1);
        if (last != null && last.key == keyIndex && ("cji:" + keyIndex).equals(lastAction)) {
            last.cycle = (last.cycle + 1) % chars.length();
            last.c = chars.charAt(last.cycle);
        } else {
            Elem e = new Elem(chars.charAt(0));
            e.key = keyIndex;
            seq.add(e);
        }
        lastAction = "cji:" + keyIndex;
        render();
    }

    private void cjiStroke(char stroke) {
        Elem last = seq.isEmpty() ? null : seq.get(seq.size() - 1);
        if (last != null && last.strokes != null && lastAction.startsWith("st:")) {
            char v = Hangul.cjiVowel(last.strokes + stroke);
            if (v != 0) {
                last.strokes = last.strokes + stroke;
                last.c = v;
                lastAction = "st:" + stroke;
                render();
                return;
            }
        }
        Elem e = new Elem(Hangul.cjiVowel(String.valueOf(stroke)));
        e.strokes = String.valueOf(stroke);
        seq.add(e);
        lastAction = "st:" + stroke;
        render();
    }

    private void cjiPunct() {
        InputConnection ic = getCurrentInputConnection();
        if (ic == null) return;
        long now = SystemClock.uptimeMillis();
        if ("punct".equals(lastAction) && now - lastPunctAt < PUNCT_CYCLE_MS) {
            punctIndex = (punctIndex + 1) % CJI_PUNCT.length();
            ic.deleteSurroundingText(1, 0);
        } else {
            commitAll();
            punctIndex = 0;
        }
        ic.commitText(String.valueOf(CJI_PUNCT.charAt(punctIndex)), 1);
        lastPunctAt = now;
        lastAction = "punct";
    }

    private void backspace() {
        if (seq.isEmpty()) {
            sendDownUpKeyEvents(KeyEvent.KEYCODE_DEL);
            lastAction = "del";
            return;
        }
        Elem last = seq.get(seq.size() - 1);
        if (last.strokes != null && last.strokes.length() > 1) {
            last.strokes = last.strokes.substring(0, last.strokes.length() - 1);
            last.c = Hangul.cjiVowel(last.strokes);
        } else {
            seq.remove(seq.size() - 1);
        }
        lastAction = "del";
        render();
    }

    /** 조합 중인 자모를 글자로 보여 준다. 앞쪽의 다 끝난 글자는 확정한다. */
    private void render() {
        InputConnection ic = getCurrentInputConnection();
        if (ic == null) return;
        lastEditAt = SystemClock.uptimeMillis();
        List<Character> jamos = new ArrayList<>();
        for (Elem e : seq) jamos.add(e.c);
        List<Hangul.Syllable> syl = Hangul.compose(jamos);
        ic.beginBatchEdit();
        try {
            if (syl.size() > 2) {
                int keepFrom = syl.get(syl.size() - 2).start;
                StringBuilder done = new StringBuilder();
                for (Hangul.Syllable x : syl) {
                    if (x.start >= keepFrom) break;
                    done.append(x.text);
                }
                ic.commitText(done.toString(), 1);
                seq.subList(0, keepFrom).clear();
                jamos.subList(0, keepFrom).clear();
                syl = Hangul.compose(jamos);
            }
            ic.setComposingText(Hangul.text(syl), 1);
            if (seq.isEmpty()) ic.finishComposingText();
        } finally {
            ic.endBatchEdit();
        }
    }

    /** 조합 중인 글자를 모두 확정한다. */
    private void commitAll() {
        if (seq.isEmpty()) return;
        lastEditAt = SystemClock.uptimeMillis();
        seq.clear();
        InputConnection ic = getCurrentInputConnection();
        if (ic != null) ic.finishComposingText();
    }

    // ───────────────────────── 음성 결과 넣기 ─────────────────────────

    private boolean needSpaceBefore(InputConnection ic) {
        CharSequence before = ic.getTextBeforeCursor(1, 0);
        return before != null && before.length() > 0 && !Character.isWhitespace(before.charAt(0));
    }

    private void showPartial(String partial) {
        InputConnection ic = getCurrentInputConnection();
        if (ic == null || partial.isEmpty()) return;
        if (!composingVoice) {
            commitAll();
            segNeedSpace = needSpaceBefore(ic);
            composingVoice = true;
        }
        lastPartial = partial;
        ic.setComposingText((segNeedSpace ? " " : "") + partial, 1);
    }

    private void commitFinal(String raw) {
        InputConnection ic = getCurrentInputConnection();
        String out = TextProcessor.apply(raw, dict, punct);
        if (ic != null) {
            if (!composingVoice) {
                commitAll();
                segNeedSpace = needSpaceBefore(ic);
            }
            if (out.isEmpty()) {
                if (composingVoice) ic.commitText("", 1);
            } else {
                boolean space = segNeedSpace && !TextProcessor.startsAttached(out);
                ic.commitText((space ? " " : "") + out, 1);
            }
        }
        composingVoice = false;
        lastPartial = "";
    }

    // ───────────────────────── 음성 인식 ─────────────────────────

    private void toggleMic() {
        handler.removeCallbacks(finishFallback);
        if (wantListening) {
            userStop();
            return;
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            showIdle(getString(R.string.kb_need_permission));
            openSettings();
            return;
        }
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            showIdle(getString(R.string.kb_no_engine));
            return;
        }
        commitAll();
        if (sessionActive) cancelSession();
        dict = Store.getList(this, Store.DICT);
        punct = Store.isPunct(this);
        continuous = Store.isContinuous(this);
        silenceMs = Store.getSilenceMs(this);
        wantListening = true;
        errorStreak = 0;
        heardAny = false;
        speaking = false;
        lastHeardAt = SystemClock.elapsedRealtime();
        updateMic();
        setStatus(getString(R.string.kb_preparing));
        startSession();
        handler.removeCallbacks(silenceCheck);
        handler.postDelayed(silenceCheck, 200);
    }

    private void startSession() {
        handler.removeCallbacks(startRunnable);
        if (!wantListening) return;
        try {
            if (recognizer == null) {
                recognizer = createRecognizer();
                recognizer.setRecognitionListener(this);
            }
            Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "ko-KR");
            intent.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
            intent.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1);
            intent.putExtra(RecognizerIntent.EXTRA_CALLING_PACKAGE, getPackageName());
            recognizer.startListening(intent);
            sessionActive = true;
        } catch (RuntimeException e) {
            sessionActive = false;
            wantListening = false;
            destroyRecognizer();
            showIdle(getString(R.string.kb_error_start));
        }
    }

    private SpeechRecognizer createRecognizer() {
        String engine = Store.getEngine(this);
        if (!engine.isEmpty()) {
            ComponentName cn = ComponentName.unflattenFromString(engine);
            if (cn != null) {
                try {
                    getPackageManager().getServiceInfo(cn, 0);
                    return SpeechRecognizer.createSpeechRecognizer(this, cn);
                } catch (PackageManager.NameNotFoundException ignored) {
                    // 고른 엔진이 지워졌으면 기본 엔진을 쓴다.
                }
            }
        }
        return SpeechRecognizer.createSpeechRecognizer(this);
    }

    /** 사용자가 마이크를 끔: 마지막 말까지 받아 적고 멈춘다. */
    private void userStop() {
        wantListening = false;
        handler.removeCallbacks(silenceCheck);
        handler.removeCallbacks(startRunnable);
        updateMic();
        if (sessionActive && recognizer != null) {
            setStatus(getString(R.string.kb_finishing));
            try {
                recognizer.stopListening();
            } catch (RuntimeException ignored) {
            }
            handler.postDelayed(finishFallback, FINISH_WAIT_MS);
        } else {
            showIdle(null);
        }
    }

    /** 키보드가 닫히는 등 바로 멈춰야 할 때. */
    private void hardStop() {
        wantListening = false;
        handler.removeCallbacks(silenceCheck);
        handler.removeCallbacks(startRunnable);
        handler.removeCallbacks(finishFallback);
        handler.removeCallbacks(backspaceRepeat);
        if (composingVoice) commitFinal(lastPartial);
        cancelSession();
        showIdle(null);
    }

    private void cancelSession() {
        sessionActive = false;
        if (recognizer != null) {
            try {
                recognizer.cancel();
            } catch (RuntimeException ignored) {
            }
        }
    }

    private void destroyRecognizer() {
        sessionActive = false;
        if (recognizer != null) {
            try {
                recognizer.destroy();
            } catch (RuntimeException ignored) {
            }
            recognizer = null;
        }
    }

    private void afterSession(String idleMessage) {
        handler.removeCallbacks(finishFallback);
        if (!wantListening) {
            showIdle(null);
            return;
        }
        if (!continuous) {
            wantListening = false;
            showIdle(idleMessage);
            return;
        }
        if (SystemClock.elapsedRealtime() - lastHeardAt > IDLE_LIMIT_MS) {
            wantListening = false;
            showIdle(getString(R.string.kb_idle_timeout));
            return;
        }
        handler.postDelayed(startRunnable, 120);
    }

    private void failStop(String message) {
        wantListening = false;
        handler.removeCallbacks(silenceCheck);
        handler.removeCallbacks(startRunnable);
        handler.removeCallbacks(finishFallback);
        destroyRecognizer();
        showIdle(message);
    }

    private static String firstResult(Bundle bundle) {
        if (bundle == null) return "";
        ArrayList<String> list = bundle.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
        if (list == null || list.isEmpty() || list.get(0) == null) return "";
        return list.get(0);
    }

    @Override
    public void onReadyForSpeech(Bundle params) {
        if (wantListening) setStatus(getString(R.string.kb_listening));
    }

    @Override
    public void onBeginningOfSpeech() {
        lastHeardAt = SystemClock.elapsedRealtime();
        speaking = true;
    }

    @Override
    public void onRmsChanged(float rmsdB) {
        if (micIcon == null || !wantListening) return;
        float scale = 1f + Math.max(0f, Math.min(rmsdB, 10f)) / 25f;
        micIcon.setScaleX(scale);
        micIcon.setScaleY(scale);
    }

    @Override
    public void onBufferReceived(byte[] buffer) {
    }

    @Override
    public void onEndOfSpeech() {
        // 말이 끝난 때부터 조용한 시간을 잰다.
        speaking = false;
        lastHeardAt = SystemClock.elapsedRealtime();
    }

    @Override
    public void onPartialResults(Bundle partialResults) {
        if (!sessionActive) return;
        String text = firstResult(partialResults);
        if (text.isEmpty()) return;
        lastHeardAt = SystemClock.elapsedRealtime();
        heardAny = true;
        showPartial(text);
    }

    @Override
    public void onResults(Bundle results) {
        if (!sessionActive) return;
        sessionActive = false;
        String text = firstResult(results);
        if (text.isEmpty()) text = lastPartial;
        speaking = false;
        if (!text.isEmpty()) heardAny = true;
        if (!text.isEmpty() || composingVoice) commitFinal(text);
        errorStreak = 0;
        if (wantListening) setStatus(getString(R.string.kb_listening));
        afterSession(null);
    }

    @Override
    public void onError(int error) {
        if (!sessionActive) return;
        sessionActive = false;
        speaking = false;
        if (composingVoice) commitFinal(lastPartial);
        if (!wantListening) {
            afterSession(null);
            return;
        }
        switch (error) {
            case SpeechRecognizer.ERROR_NO_MATCH:
            case SpeechRecognizer.ERROR_SPEECH_TIMEOUT:
                afterSession(getString(R.string.kb_no_speech));
                return;
            case SpeechRecognizer.ERROR_RECOGNIZER_BUSY:
            case SpeechRecognizer.ERROR_CLIENT:
            case 11: // ERROR_SERVER_DISCONNECTED
                errorStreak++;
                if (errorStreak < 4) {
                    destroyRecognizer();
                    handler.postDelayed(startRunnable, 400);
                    return;
                }
                failStop(getString(R.string.kb_error_generic, error));
                return;
            case SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS:
                failStop(getString(R.string.kb_need_permission));
                return;
            case SpeechRecognizer.ERROR_NETWORK:
            case SpeechRecognizer.ERROR_NETWORK_TIMEOUT:
                failStop(getString(R.string.kb_error_network));
                return;
            case 12: // ERROR_LANGUAGE_NOT_SUPPORTED
            case 13: // ERROR_LANGUAGE_UNAVAILABLE
                failStop(getString(R.string.kb_error_language));
                return;
            default:
                failStop(getString(R.string.kb_error_generic, error));
        }
    }

    @Override
    public void onEvent(int eventType, Bundle params) {
    }

    // ───────────────────────── 기타 ─────────────────────────

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private void openSettings() {
        Intent intent = new Intent(this, MainActivity.class);
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        startActivity(intent);
    }
}
