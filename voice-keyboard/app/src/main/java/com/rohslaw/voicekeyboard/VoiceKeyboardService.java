package com.rohslaw.voicekeyboard;

import android.Manifest;
import android.content.ClipData;
import android.content.ClipDescription;
import android.content.ClipboardManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.inputmethodservice.InputMethodService;
import android.media.AudioManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Process;
import android.os.Looper;
import android.os.PersistableBundle;
import android.os.SystemClock;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.text.InputType;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputConnection;
import android.view.inputmethod.InputMethodManager;
import android.view.inputmethod.InputMethodSubtype;
import android.widget.FrameLayout;
import android.widget.HorizontalScrollView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;

/**
 * 말로 쓰는 키보드: 천지인·쿼티 한글 자판, 영문·숫자·기호 자판, 이모티콘·클립보드·텍스트 편집 화면,
 * 추천 단어와 음성 입력을 한 키보드에 담는다.
 * 스페이스바를 왼쪽→오른쪽으로 밀면 한/영, 오른쪽→왼쪽으로 밀면 말하기.
 */
public class VoiceKeyboardService extends InputMethodService implements RecognitionListener {

    private static final long IDLE_LIMIT_MS = 60_000L;
    private static final long FINISH_WAIT_MS = 2_000L;
    private static final long PUNCT_CYCLE_MS = 1_000L;
    private static final long FIRST_WORD_WAIT_MS = 8_000L;
    private static final long DOUBLE_SPACE_MS = 450L;
    private static final int MAX_CLIPS = 20;
    private static final int MAX_RECENT_EMOJI = 22;
    private static final int EMOJI_PER_PAGE = 22;

    private static final int LANG_KO = 0, LANG_EN = 1;
    private static final int PAGE_LETTERS = 0, PAGE_SYM1 = 1, PAGE_SYM2 = 2,
            PAGE_EMOJI = 3, PAGE_EDIT = 4, PAGE_CLIP = 5, PAGE_NUM = 6, PAGE_CALC = 7;
    /** 계산기에 친 식. */
    private final StringBuilder calcExpr = new StringBuilder();
    private static final String CJI_PUNCT = ".,?!";
    private static final int[] ROW_DP = {46, 54, 62, 76};    // 마지막은 '큰 글씨·큰 단추' 모드

    private final Handler handler = new Handler(Looper.getMainLooper());

    // ── 화면
    private Context ui;
    private KeyboardView keysArea;
    private FrameLayout keysHolder;
    private ScrollView clipPanel;
    private TextView statusView;
    private HorizontalScrollView middleScroll;
    private LinearLayout middleRow;
    private View micKey;
    // 마이크만 화면: 삼성 키보드 등을 기본으로 두고 말할 때만 이 키보드로 넘어오는 방식
    private boolean micOnly;
    private boolean micOnlyKeys;          // 마이크만 화면에서 잠깐 자판을 펼침
    private boolean returnArmed;          // 이번 말하기가 끝나면 이전 키보드로 돌아감
    private View bodyView;
    private View micPanel;
    private ImageView bigMic;
    private View bigMicBox;
    private TextView bigHint;
    private View micBar;                  // 작은 마이크 바 (한 줄 높이)
    private ImageView barMic;
    private View barMicBox;
    private TextView barHint;
    private boolean micBarShowing;
    private ImageView micIcon;
    private KeyboardView.Key spaceKey;
    private String spaceText = "";
    private boolean statusShowing;
    private boolean toolsShowing;
    private List<String> suggestions = new ArrayList<>();
    private int builtTheme = -1, builtHeight = -1, builtOneHand = -1, builtMicPos = -1;
    private String builtTopRow = "";
    private boolean builtStripHidden;

    // ── 자판 상태
    private int lang = LANG_KO;
    private int page = PAGE_LETTERS;
    private int shift; // 0 끔, 1 한 번, 2 고정
    private boolean autoShifted;
    private long lastShiftTap;
    private boolean cjiLayout = true;
    private boolean spaceOnce;
    private int hapticLevel = 1;
    private int micPos;
    private KeyboardView.Key micKeyOnBoard;
    private boolean sound;
    private boolean previewOn = true;
    private boolean doubleSpace = true;
    private boolean autoCap = true;
    private boolean suggestOn = true;
    private boolean numbersOnTop;
    private boolean fieldNoLearn;
    private boolean fieldCaps;
    private int emojiGroup = 1;
    private int emojiPage;
    private boolean selectMode;
    private int repeatDelay = 60;
    private String repeatAction = "";
    private Vibrator vibrator;
    private boolean hasVibrator;
    private final VibrationEffect[] effects = new VibrationEffect[4];
    /** 진동·키 소리는 시스템에 묻고 기다리는 일이라 따로 돌려, 글자 입력과 키 그리기가 기다리지 않게 한다. */
    private HandlerThread feedbackThread;
    private Handler feedback;
    /** 낱말 배우기를 글자 입력 뒤로 미룰 때, 끝에서 빼고 볼 글자 수(방금 넣은 띄어쓰기·문장부호). */
    private int learnDrop;
    /** 위 줄을 평소에 숨기는지, 위 줄 자체, ☰에서 문구 목록을 연 상태인지. */
    private boolean stripHidden;
    private View stripView;
    private boolean phrasesShowing;
    /** 오타 교정·사전 교정. 바로 다음에 ⌫를 누르면 되돌린다. */
    private boolean autoCorrect, dictTyping;
    private final List<java.util.regex.Pattern> dictEnds = new ArrayList<>();
    private final List<String> dictTos = new ArrayList<>();
    private boolean corrActive;
    private String corrOriginal = "", corrReplaced = "", corrSep = "";
    /** 천지인에서 첫 띄어쓰기로 글자만 확정했을 때, 다음 띄어쓰기를 낱말 끝으로 본다. */
    private boolean pendingWordEnd, wordEndFromConfirm;
    /** 방금 끝난 낱말과 그 뒤로 지운 글자 수: 지우고 다시 친 낱말에서 내 오타 고침을 배운다. */
    private String lastEnded;
    private int delsSinceEnd;
    /** 교정 종류: 0 단축어, 1 사전, 2 오타, 3 날짜 (오타만 되돌릴 때 '지킨 낱말'로 남긴다). */
    private int corrKind;
    private List<String[]> shortcuts = new ArrayList<>();
    private boolean date8;
    /** 스페이스바를 길게 눌러 커서 옮기기, ⌫를 밀어 낱말 지우기. */
    private boolean cursorMode;
    private int cursorSteps;
    private int delSwipeWords;
    /** 지금 입력칸: 앱 이름, 숫자 칸 종류(0 숫자, 1 전화, 2 날짜·시간), 주소·비밀번호 칸인지. */
    private String fieldPkg = "";
    private int numKind;
    private boolean fieldEnglish;
    private int loadedDataVer = -1;
    private AudioManager audio;
    private Words words;
    private ClipboardManager clipboard;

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
    private boolean lastCycled;
    private long lastPunctAt;
    private int punctIndex;
    private long lastSpaceAt;
    /** 키보드가 마지막으로 글자를 바꾼 때. 이 직후에 오는 커서 알림은 키보드 자신이 바꾼 것이다. */
    private long lastEditAt;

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

    /** 지우기·화살표를 누르고 있으면 되풀이한다. 오래 누를수록 빨라진다. */
    private final Runnable repeatRunnable = new Runnable() {
        @Override
        public void run() {
            if ("del".equals(repeatAction)) {
                backspace();
            } else {
                editAction(repeatAction);
            }
            repeatDelay = Math.max(30, repeatDelay - 5);
            handler.postDelayed(this, repeatDelay);
        }
    };

    private final Runnable autoListen = new Runnable() {
        @Override
        public void run() {
            if (micOnly && !micOnlyKeys && !wantListening) toggleMic();
        }
    };

    private final Runnable goBack = new Runnable() {
        @Override
        public void run() {
            if (!micOnly || wantListening || micOnlyKeys) return;
            if (!backToPrevious()) setBigHint("이전 키보드가 없습니다. 아래 ⌨ 자판을 쓰세요.");
        }
    };

    private final Runnable clearStatus = new Runnable() {
        @Override
        public void run() {
            if (!wantListening && !sessionActive) showMiddle();
        }
    };

    /** 글자를 넣은 뒤 추천 단어와 영어 대문자 상태를 고친다 (키 반응을 늦추지 않게 조금 뒤에). */
    private final Runnable afterInput = new Runnable() {
        @Override
        public void run() {
            updateSuggestions();
        }
    };

    private final Runnable autoShiftTask = new Runnable() {
        @Override
        public void run() {
            autoShift();
        }
    };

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

    private final ClipboardManager.OnPrimaryClipChangedListener clipListener =
            new ClipboardManager.OnPrimaryClipChangedListener() {
                @Override
                public void onPrimaryClipChanged() {
                    rememberClip();
                }
            };

    // ───────────────────────── 생명주기 ─────────────────────────

    @Override
    public void onCreate() {
        super.onCreate();
        feedbackThread = new HandlerThread("key-feedback", Process.THREAD_PRIORITY_DISPLAY);
        feedbackThread.start();
        feedback = new Handler(feedbackThread.getLooper());
        reloadWords();
        vibrator = (Vibrator) getSystemService(Context.VIBRATOR_SERVICE);
        hasVibrator = vibrator != null && vibrator.hasVibrator();
        audio = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
        clipboard = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (clipboard != null) clipboard.addPrimaryClipChangedListener(clipListener);
    }

    /** 추천 단어장은 뒤에서 불러와, 키보드가 처음 뜰 때 기다리지 않게 한다. */
    private void reloadWords() {
        final Context app = getApplicationContext();
        new Thread(new Runnable() {
            @Override
            public void run() {
                Process.setThreadPriority(Process.THREAD_PRIORITY_BACKGROUND);
                final Words loaded = new Words(app);
                handler.post(new Runnable() {
                    @Override
                    public void run() {
                        words = loaded;
                    }
                });
            }
        }, "words-load").start();
    }

    @Override
    public View onCreateInputView() {
        loadPrefs();
        builtTheme = Store.getTheme(this);
        builtHeight = effHeight();
        builtOneHand = Store.getOneHand(this);
        builtMicPos = Store.getMicPos(this);
        builtTopRow = Store.getTopRow(this);
        builtStripHidden = Store.isStripHidden(this);
        Configuration conf = new Configuration(getResources().getConfiguration());
        if (builtTheme != 0) {
            int night = builtTheme == 2 ? Configuration.UI_MODE_NIGHT_YES : Configuration.UI_MODE_NIGHT_NO;
            conf.uiMode = (conf.uiMode & ~Configuration.UI_MODE_NIGHT_MASK) | night;
        }
        ui = createConfigurationContext(conf);

        LinearLayout root = new LinearLayout(ui);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(ui.getColor(R.color.kb_bg));
        root.setPadding(dp(3), dp(2), dp(3), dp(4));
        root.setClipChildren(false);
        root.setClipToPadding(false);
        stripView = buildStrip();
        root.addView(stripView, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(44)));

        keysHolder = new FrameLayout(ui);
        keysHolder.setClipChildren(false);
        keysArea = new KeyboardView(ui);
        keysArea.setListener(keyListener);
        keysArea.importBias(Store.getText(this, "touch_bias"));
        keysArea.biasOn = Store.flagOn(this, "touch_bias_on", true);
        keysArea.setTextScale(Store.keyTextScale(this));
        keysArea.setPreviewOn(previewOn);
        keysHolder.addView(keysArea, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        clipPanel = new ScrollView(ui);
        clipPanel.setVisibility(View.GONE);
        keysHolder.addView(clipPanel, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));

        LinearLayout body = new LinearLayout(ui);
        body.setOrientation(LinearLayout.HORIZONTAL);
        body.setClipChildren(false);
        int rowsHeight = dp(ROW_DP[Math.max(0, Math.min(3, builtHeight))]) * 4;
        if (builtOneHand == 0) {
            body.addView(keysHolder, new LinearLayout.LayoutParams(0, rowsHeight, 1f));
        } else {
            View side = buildOneHandSide();
            if (builtOneHand == 1) {
                body.addView(keysHolder, new LinearLayout.LayoutParams(0, rowsHeight, 0.8f));
                body.addView(side, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 0.2f));
            } else {
                body.addView(side, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 0.2f));
                body.addView(keysHolder, new LinearLayout.LayoutParams(0, rowsHeight, 0.8f));
            }
        }
        root.addView(body, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT));
        bodyView = body;
        micPanel = buildMicPanel();
        root.addView(micPanel, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, rowsHeight));
        micBar = buildMicBar();
        root.addView(micBar, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(56)));
        applyMicOnly();
        buildKeys();
        showIdle(null);
        return root;
    }

    @Override
    public void onStartInputView(EditorInfo info, boolean restarting) {
        super.onStartInputView(info, restarting);
        loadPrefs();
        Updater.backgroundCheck(this);      // 하루 한 번, 뒤에서 새 버전 확인 → 휴대폰 알림
        if (keysArea != null && (Store.getTheme(this) != builtTheme || effHeight() != builtHeight
                || Store.getOneHand(this) != builtOneHand || Store.getMicPos(this) != builtMicPos
                || !Store.getTopRow(this).equals(builtTopRow) || Store.isStripHidden(this) != builtStripHidden)) {
            setInputView(onCreateInputView());
        }
        seq.clear();
        lastAction = "";
        shift = 0;
        autoShifted = false;
        selectMode = false;
        toolsShowing = false;
        phrasesShowing = false;
        lastEnded = null;
        prevWord = null;
        resetTyped();
        wordBufValid = false;
        int cls = info == null ? 0 : info.inputType & InputType.TYPE_MASK_CLASS;
        int variation = info == null ? 0 : info.inputType & InputType.TYPE_MASK_VARIATION;
        boolean secret = cls == InputType.TYPE_CLASS_TEXT && (variation == InputType.TYPE_TEXT_VARIATION_PASSWORD
                || variation == InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
                || variation == InputType.TYPE_TEXT_VARIATION_WEB_PASSWORD);
        boolean address = cls == InputType.TYPE_CLASS_TEXT && (variation == InputType.TYPE_TEXT_VARIATION_URI
                || variation == InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS
                || variation == InputType.TYPE_TEXT_VARIATION_WEB_EMAIL_ADDRESS);
        fieldNoLearn = secret || address || cls != InputType.TYPE_CLASS_TEXT || shared();
        fieldKind = shared() && cls == InputType.TYPE_CLASS_TEXT && !secret ? guessField(info) : FIELD_FREE;
        fieldCaps = cls == InputType.TYPE_CLASS_TEXT && !secret && !address;
        fieldPkg = info == null || info.packageName == null ? "" : info.packageName;
        fieldEnglish = secret || address;
        int ver = Store.getDataVersion(this);
        if (loadedDataVer >= 0 && ver != loadedDataVer) reloadWords();
        loadedDataVer = ver;
        if (cls == InputType.TYPE_CLASS_NUMBER || cls == InputType.TYPE_CLASS_PHONE
                || cls == InputType.TYPE_CLASS_DATETIME) {
            numKind = cls == InputType.TYPE_CLASS_PHONE ? 1 : cls == InputType.TYPE_CLASS_DATETIME ? 2 : 0;
            page = PAGE_NUM;
        } else if (fieldKind == FIELD_BIRTH || fieldKind == FIELD_PHONE) {
            // 동의서의 생년월일·연락처 칸이 글자 칸으로 되어 있어도 숫자 자판부터
            numKind = fieldKind == FIELD_PHONE ? 1 : 0;
            page = PAGE_NUM;
        } else if (!restarting || page >= PAGE_EMOJI) {
            page = PAGE_LETTERS;
            // 주소·비밀번호 칸은 영어로, 아니면 그 앱에서 마지막에 쓴 언어로 시작한다.
            int appLang = Store.getAppLang(this, fieldPkg);
            lang = fieldEnglish ? LANG_EN : appLang >= 0 ? appLang : Store.getLang(this);
        }
        suggestions = new ArrayList<>();
        if (keysArea != null) {
            keysArea.setPreviewOn(previewOn);
            keysArea.setTextScale(Store.keyTextScale(this));
            keysArea.biasOn = Store.flagOn(this, "touch_bias_on", true);
            if (Store.flagOn(this, "touch_bias_reset", false)) {
                keysArea.importBias("");
                Store.setFlagOn(this, "touch_bias_reset", false);
            }
            buildKeys();
            if (!wantListening) showIdle(null);
            scheduleAfterInput();
        }
        // 📷 찍어서 넣기에서 '넣기'를 누르고 돌아왔으면 읽은 글을 넣는다 (10분 안에만)
        if (CaptureActivity.pending != null) {
            String t = CaptureActivity.pending;
            CaptureActivity.pending = null;
            InputConnection pic = getCurrentInputConnection();
            if (pic != null && System.currentTimeMillis() - CaptureActivity.pendingAt < 600000) {
                commitAll();
                pic.commitText(t, 1);
            }
        }
        micOnlyKeys = false;
        returnArmed = false;
        handler.removeCallbacks(goBack);
        micOnly = wantMicOnly();
        applyMicOnly();
        if (micOnly && !wantListening) {
            handler.removeCallbacks(autoListen);
            handler.postDelayed(autoListen, 250);
        }
    }

    @Override
    protected void onCurrentInputMethodSubtypeChanged(InputMethodSubtype subtype) {
        super.onCurrentInputMethodSubtypeChanged(subtype);
        boolean want = wantMicOnly();
        if (want == micOnly) return;
        micOnly = want;
        micOnlyKeys = false;
        applyMicOnly();
        if (micOnly && !wantListening) {
            handler.removeCallbacks(autoListen);
            handler.postDelayed(autoListen, 250);
        }
    }

    /** 키 높이: 설정값, '큰 글씨·큰 단추' 모드면 가장 크게. */
    private int effHeight() {
        return Store.flagOn(this, "big_mode", false) ? 3 : Store.getHeight(this);
    }

    /** 공용 기기 모드: 여러 사람이 같은 태블릿을 쓸 때 (병원 설문 등) — 배우기·추천·AI·설정 단추를 끈다. */
    private boolean shared() {
        return Store.flagOn(this, "shared_device", false);
    }

    // 동의서·설문: 칸 이름(안내 글)을 보고 알맞은 자판과 빠른 단추를 띄운다
    private static final int FIELD_FREE = 0, FIELD_NAME = 1, FIELD_BIRTH = 2, FIELD_PHONE = 3, FIELD_DATE = 4,
            FIELD_RELATION = 5, FIELD_OPINION = 6;
    private int fieldKind = FIELD_FREE;

    private static int guessField(EditorInfo info) {
        if (info == null) return FIELD_FREE;
        StringBuilder sb = new StringBuilder();
        if (info.hintText != null) sb.append(info.hintText).append(' ');
        if (info.label != null) sb.append(info.label).append(' ');
        if (info.fieldName != null) sb.append(info.fieldName);
        String h = sb.toString().replace(" ", "");
        if (h.isEmpty()) return FIELD_FREE;
        if (h.matches(".*(관계|relation).*")) return FIELD_RELATION;
        if (h.matches(".*(생년월일|생일|출생|birth).*")) return FIELD_BIRTH;
        if (h.matches(".*(연락처|전화|휴대폰|핸드폰|phone|tel).*")) return FIELD_PHONE;
        if (h.matches(".*(날짜|일자|작성일|서명일|date).*")) return FIELD_DATE;
        if (h.matches(".*(성명|이름|환자명|보호자명|서명자|name).*")) return FIELD_NAME;
        if (h.matches(".*(의견|건의|불편|기타|내용|사유|하고싶은|자유|적어|comment|opinion).*")) return FIELD_OPINION;
        return FIELD_FREE;
    }

    /** 공용 기기에서 이 칸에 맞는 빠른 단추를 위 줄에 넣는다. 넣었으면 true. */
    private boolean contextChips() {
        if (!shared() || middleRow == null) return false;
        List<String> items = new ArrayList<>();
        String guide = null;
        switch (fieldKind) {
            case FIELD_RELATION:
                for (String x : new String[]{"본인", "배우자", "자녀", "부모", "형제자매", "친척", "법정대리인", "보호자"}) items.add(x);
                break;
            case FIELD_DATE:
                items.add(Store.fill("{오늘}"));
                break;
            case FIELD_NAME:
                guide = "이름은 또박또박 말하거나 자판으로 쓰세요";
                break;
            case FIELD_BIRTH:
                guide = "숫자 8자리로 쓰세요 (예: 19840115)";
                break;
            case FIELD_PHONE:
                guide = "숫자만 쓰세요 (예: 01012345678)";
                break;
            case FIELD_OPINION:
            case FIELD_FREE:
                for (String[] p : Store.getList(this, Store.SURVEY)) {
                    if (fieldKind == FIELD_FREE) break;     // 의견란일 때만
                    items.add(p[1]);
                }
                break;
        }
        if (items.isEmpty() && guide == null) return false;
        if (guide != null) {
            TextView g = new TextView(ui);
            g.setText(guide);
            g.setTextColor(ui.getColor(R.color.kb_text));
            g.setTextSize(TypedValue.COMPLEX_UNIT_SP, Store.flagOn(this, "big_mode", false) ? 18 : 14);
            g.setPadding(dp(10), 0, dp(10), 0);
            g.setGravity(Gravity.CENTER_VERTICAL);
            middleRow.addView(g, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.MATCH_PARENT));
        }
        for (final String x : items) {
            TextView c = chip(x, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    buzz();
                    beforeKey();
                    commitAll();
                    InputConnection ic = getCurrentInputConnection();
                    if (ic == null) return;
                    if (fieldKind == FIELD_RELATION || fieldKind == FIELD_DATE) {
                        // 한 칸에 하나만: 이미 적힌 글을 바꾼다
                        CharSequence b = ic.getTextBeforeCursor(200, 0), a = ic.getTextAfterCursor(200, 0);
                        ic.deleteSurroundingText(b == null ? 0 : b.length(), a == null ? 0 : a.length());
                    } else if (needSpaceBefore(ic)) {
                        ic.commitText(" ", 1);
                    }
                    ic.commitText(x, 1);
                    wordBufValid = false;
                    if (easy()) {
                        setStatus("✅ 입력되었습니다");
                        handler.postDelayed(clearStatus, 2000);
                        say("입력되었습니다", null);
                    }
                }
            });
            if (Store.flagOn(this, "big_mode", false)) c.setTextSize(TypedValue.COMPLEX_UNIT_SP, 19);
            middleRow.addView(c);
        }
        return true;
    }

    // ───────── 쉬운 안내 (글자·소리) ─────────
    private android.speech.tts.TextToSpeech tts;
    private boolean ttsReady;

    private void ensureTts() {
        if (tts != null) return;
        tts = new android.speech.tts.TextToSpeech(getApplicationContext(), new android.speech.tts.TextToSpeech.OnInitListener() {
            @Override
            public void onInit(int status) {
                if (status == android.speech.tts.TextToSpeech.SUCCESS && tts != null) {
                    tts.setLanguage(java.util.Locale.KOREAN);
                    tts.setSpeechRate(0.9f);
                    ttsReady = true;
                }
            }
        });
    }

    /** 말로 안내한다. 다 말한 뒤 after를 부른다 (안내가 마이크에 들어가지 않게, 듣기는 그 뒤에 시작). */
    private void say(String text, final Runnable after) {
        if (!Store.flagOn(this, "easy_voice", false) || tts == null || !ttsReady) {
            if (after != null) handler.post(after);
            return;
        }
        final String id = "g" + SystemClock.uptimeMillis();
        tts.setOnUtteranceProgressListener(new android.speech.tts.UtteranceProgressListener() {
            @Override
            public void onStart(String u) {
            }

            @Override
            public void onDone(String u) {
                if (after != null && id.equals(u)) handler.postDelayed(after, 150);
            }

            @Override
            public void onError(String u) {
                if (after != null && id.equals(u)) handler.post(after);
            }
        });
        tts.speak(text, android.speech.tts.TextToSpeech.QUEUE_FLUSH, null, id);
    }

    private boolean easy() {
        return Store.flagOn(this, "easy_guide", false);
    }

    /** 다른 키보드의 마이크 단추로 불려 왔거나(음성 입력), 설정에서 '마이크만'을 골랐으면 마이크 화면을 띄운다. */
    private boolean wantMicOnly() {
        try {
            InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
            InputMethodSubtype st = imm == null ? null : imm.getCurrentInputMethodSubtype();
            if (st != null && "voice".equals(st.getMode())) return true;
        } catch (RuntimeException ignored) {
        }
        return Store.flagOn(this, "mic_only", false);
    }

    private void applyMicOnly() {
        if (bodyView == null || micPanel == null) return;
        boolean mic = micOnly && !micOnlyKeys;
        boolean small = mic && Store.flagOn(this, "mic_compact", false);
        micBarShowing = small;
        bodyView.setVisibility(mic ? View.GONE : View.VISIBLE);
        micPanel.setVisibility(mic && !small ? View.VISIBLE : View.GONE);
        if (micBar != null) micBar.setVisibility(small ? View.VISIBLE : View.GONE);
        if (micKey != null) micKey.setVisibility(mic ? View.GONE : View.VISIBLE);
        updateStripVisibility();
        if (mic) setBigHint(null);
    }

    /** 이전에 쓰던 키보드(삼성 키보드 등)로 돌아간다. */
    private boolean backToPrevious() {
        commitAll();
        try {
            if (Build.VERSION.SDK_INT >= 28) return switchToPreviousInputMethod();
            InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
            if (imm == null || getWindow() == null || getWindow().getWindow() == null) return false;
            return imm.switchToLastInputMethod(getWindow().getWindow().getAttributes().token);
        } catch (RuntimeException e) {
            return false;
        }
    }

    private void setBigHint(String text) {
        if (bigHint == null && barHint == null) return;
        if (text == null) {
            text = wantListening ? "듣고 있습니다. 말이 끝나면 이전 키보드로 돌아갑니다."
                    : "가운데 마이크를 누르고 말하세요.";
        }
        if (bigHint != null) bigHint.setText(text);
        if (barHint != null) barHint.setText(text.replace("가운데 마이크", "마이크"));
    }

    /** 작은 마이크 바: ⌨ · 🎤 · 안내 · ⌫ · ↩ 를 한 줄에. 앱 화면을 넓게 보며 말할 때. */
    private View buildMicBar() {
        LinearLayout bar = new LinearLayout(ui);
        bar.setOrientation(LinearLayout.HORIZONTAL);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setPadding(dp(4), dp(4), dp(4), dp(4));
        String[] labels = {"⌨", "MIC", "HINT", "⌫", "↩"};
        String[] descs = {"자판 펼치기", "말하기", "", "지우기", "이전 키보드로 돌아가기"};
        final int[] which = {0, -1, -1, 1, 3};
        for (int i = 0; i < labels.length; i++) {
            if ("MIC".equals(labels[i])) {
                LinearLayout box = new LinearLayout(ui);
                box.setGravity(Gravity.CENTER);
                box.setBackgroundResource(R.drawable.key_mic);
                barMic = new ImageView(ui);
                barMic.setImageResource(R.drawable.ic_mic);
                barMic.setColorFilter(ui.getColor(R.color.kb_on_accent));
                box.addView(barMic, new LinearLayout.LayoutParams(dp(24), dp(24)));
                box.setContentDescription(descs[i]);
                box.setOnClickListener(new View.OnClickListener() {
                    @Override
                    public void onClick(View v) {
                        buzz();
                        handler.removeCallbacks(goBack);
                        handler.removeCallbacks(autoListen);
                        toggleMic();
                    }
                });
                barMicBox = box;
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(56), dp(44));
                lp.setMargins(dp(3), 0, dp(3), 0);
                bar.addView(box, lp);
                continue;
            }
            if ("HINT".equals(labels[i])) {
                barHint = new TextView(ui);
                barHint.setTextColor(ui.getColor(R.color.kb_text));
                barHint.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
                barHint.setSingleLine(true);
                barHint.setEllipsize(TextUtils.TruncateAt.END);
                barHint.setPadding(dp(6), 0, dp(6), 0);
                bar.addView(barHint, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
                continue;
            }
            final int w = which[i];
            TextView b = new TextView(ui);
            b.setText(labels[i]);
            b.setContentDescription(descs[i]);
            b.setGravity(Gravity.CENTER);
            b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
            b.setTextColor(ui.getColor(R.color.kb_text));
            b.setBackgroundResource(R.drawable.key_func_bg);
            b.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    buzz();
                    handler.removeCallbacks(goBack);
                    handler.removeCallbacks(autoListen);
                    micPanelButton(w);
                }
            });
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(48), dp(44));
            lp.setMargins(dp(3), 0, dp(3), 0);
            bar.addView(b, lp);
        }
        return bar;
    }

    /** 마이크만 화면: 큰 마이크와 ⌨ 자판 · ⌫ · ↵ · 돌아가기. */
    private View buildMicPanel() {
        LinearLayout panel = new LinearLayout(ui);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setGravity(Gravity.CENTER_HORIZONTAL);

        bigHint = new TextView(ui);
        bigHint.setTextColor(ui.getColor(R.color.kb_text));
        bigHint.setTextSize(TypedValue.COMPLEX_UNIT_SP, Store.flagOn(this, "big_mode", false) ? 20 : 14);
        bigHint.setGravity(Gravity.CENTER);
        bigHint.setSingleLine(true);
        bigHint.setEllipsize(TextUtils.TruncateAt.END);
        panel.addView(bigHint, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(32)));

        FrameLayout center = new FrameLayout(ui);
        LinearLayout box = new LinearLayout(ui);
        box.setGravity(Gravity.CENTER);
        box.setBackgroundResource(R.drawable.key_mic);
        bigMic = new ImageView(ui);
        bigMic.setImageResource(R.drawable.ic_mic);
        bigMic.setColorFilter(ui.getColor(R.color.kb_on_accent));
        box.addView(bigMic, new LinearLayout.LayoutParams(dp(44), dp(44)));
        box.setContentDescription("말하기");
        box.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                buzz();
                handler.removeCallbacks(goBack);
                handler.removeCallbacks(autoListen);
                toggleMic();
            }
        });
        bigMicBox = box;
        int big = Store.flagOn(this, "big_mode", false) ? 128 : 96;
        center.addView(box, new FrameLayout.LayoutParams(dp(big), dp(big), Gravity.CENTER));
        panel.addView(center, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));

        LinearLayout row = new LinearLayout(ui);
        row.setOrientation(LinearLayout.HORIZONTAL);
        String[] labels = {"⌨ 자판", "⌫", "↵", "↩ 돌아가기"};
        String[] descs = {"자판 펼치기", "지우기", "줄 바꾸기", "이전 키보드로 돌아가기"};
        for (int i = 0; i < labels.length; i++) {
            final int which = i;
            TextView b = new TextView(ui);
            b.setText(labels[i]);
            b.setContentDescription(descs[i]);
            b.setGravity(Gravity.CENTER);
            b.setSingleLine(true);
            b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
            b.setTextColor(ui.getColor(R.color.kb_text));
            b.setBackgroundResource(R.drawable.key_func_bg);
            b.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    buzz();
                    handler.removeCallbacks(goBack);
                    handler.removeCallbacks(autoListen);
                    micPanelButton(which);
                }
            });
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, dp(46), 1f);
            lp.setMargins(dp(3), dp(3), dp(3), dp(3));
            row.addView(b, lp);
        }
        panel.addView(row, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT));
        return panel;
    }

    private void micPanelButton(int which) {
        InputConnection ic = getCurrentInputConnection();
        switch (which) {
            case 0: // 자판 펼치기: 이번에는 이 키보드로 계속 쓴다
                if (wantListening) userStop();
                returnArmed = false;
                micOnlyKeys = true;
                applyMicOnly();
                break;
            case 1:
                returnArmed = false;
                commitAll();
                if (ic != null) {
                    CharSequence sel = ic.getSelectedText(0);
                    if (sel != null && sel.length() > 0) ic.commitText("", 1);
                    else ic.deleteSurroundingText(1, 0);
                }
                break;
            case 2:
                returnArmed = false;
                commitAll();
                if (ic != null) ic.commitText("\n", 1);
                break;
            default:
                if (wantListening) hardStop();
                returnArmed = false;
                if (!backToPrevious()) setBigHint("이전 키보드가 없습니다. ⌨ 자판을 쓰세요.");
        }
    }

    @Override
    public void onFinishInputView(boolean finishingInput) {
        if (shared()) {               // 다음 사람에게 앞사람의 글이 남지 않게
            lastVoiceOut = "";
            lastRemoved = null;
            lastPartial = "";
            CaptureActivity.pending = null;
            corrActive = false;
            wordBufValid = false;
        }
        handler.removeCallbacks(autoListen);
        handler.removeCallbacks(goBack);
        returnArmed = false;
        hardStop();
        if (kiwi != null) {
            kiwi.release();
            kiwi = null;
        }
        commitAll();
        if (keysArea != null) {
            Store.setText(this, "touch_bias", keysArea.exportBias());
        }
        // 키를 누른 순간부터 글자를 보낼 때까지 걸린 시간 (설정에서 보여 줌)
        if (KeyboardView.latCount > 0) {
            Store.saveLatency(this, KeyboardView.latSum / (float) KeyboardView.latCount, KeyboardView.latMax,
                    KeyboardView.latCount);
        }
        // 그사이 백업을 불러왔으면 예전 낱말장으로 덮어쓰지 않고 새로 읽는다.
        if (Store.getDataVersion(this) != loadedDataVer) {
            reloadWords();
            loadedDataVer = Store.getDataVersion(this);
        } else if (words != null) {
            words.save();
        }
        super.onFinishInputView(finishingInput);
    }

    @Override
    public void onDestroy() {
        if (tts != null) {
            tts.shutdown();
            tts = null;
        }
        hardStop();
        destroyRecognizer();
        if (clipboard != null) clipboard.removePrimaryClipChangedListener(clipListener);
        if (words != null) words.save();
        if (feedbackThread != null) feedbackThread.quitSafely();
        if (spellSession != null) spellSession.close();
        if (kiwi != null) kiwi.release();
        wordWorker.shutdown();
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
        // 키보드가 방금 글자를 바꾼 직후의 알림은 늦게 도착한 것일 수 있어 무시한다
        // (이를 손가락 이동으로 잘못 알면 조합이 끊겨 '이ㅆ', 'ㅇㅣ'처럼 글자가 떨어진다).
        if (SystemClock.uptimeMillis() - lastEditAt < 500) return;
        if (newSelStart == newSelEnd && seq.isEmpty() && !fieldNoLearn && !wantListening && page == PAGE_LETTERS) {
            handler.removeCallbacks(tapCheck);
            handler.postDelayed(tapCheck, 150);
        }
        if (newSelStart != oldSelStart || newSelEnd != oldSelEnd) {
            if (seq.isEmpty()) {
                prevWord = null;
                resetTyped();
                wordBufValid = false;
            }
        }
        // 손가락으로 커서를 옮기면 조합 중이던 글자를 확정한다.
        if (!seq.isEmpty() && (newSelStart != candidatesEnd || newSelEnd != candidatesEnd)) {
            seq.clear();
            lastAction = "";
            InputConnection ic = getCurrentInputConnection();
            if (ic != null) ic.finishComposingText();
        }
        scheduleAfterInput();
    }

    private void loadPrefs() {
        cjiLayout = !"qwerty".equals(Store.getKoLayout(this));
        spaceOnce = Store.isSpaceOnce(this);
        hapticLevel = Store.getHapticLevel(this);
        micPos = Store.getMicPos(this);
        stripHidden = Store.isStripHidden(this);
        // 위 줄을 숨기면 위 줄에 있던 마이크는 자판의 숫자키(!#1) 옆으로 옮긴다.
        if (stripHidden && micPos <= 1) micPos = 2;
        sound = Store.isSound(this);
        previewOn = Store.isPreview(this);
        doubleSpace = Store.isDoubleSpace(this);
        autoCap = Store.isAutoCap(this);
        suggestOn = Store.isSuggest(this) && !Store.flagOn(this, "shared_device", false);
        if (Store.flagOn(this, "easy_voice", false)) ensureTts();
        numbersOnTop = "numbers".equals(Store.getTopRow(this));
        dict = Store.getList(this, Store.DICT);
        autoCorrect = Store.isAutoCorrect(this);
        shortcuts = Store.getList(this, Store.SHORTCUTS);
        date8 = Store.isDate8(this);
        secureMode = Store.flagOn(this, "secure", false);
        correctionNotice = Store.flagOn(this, "notice_fix", true);
        systemSpell = Store.flagOn(this, "system_spell", true);
        voiceCommands = Store.flagOn(this, "voice_cmd", true);
        dictTyping = Store.isDictTyping(this);
        dictEnds.clear();
        dictTos.clear();
        for (String[] pair : dict) {
            java.util.regex.Pattern p = TextProcessor.endPattern(pair[0]);
            if (p == null) continue;
            dictEnds.add(p);
            dictTos.add(pair[1] == null ? "" : pair[1]);
        }
        punct = Store.isPunct(this);
        continuous = Store.isContinuous(this);
        silenceMs = Store.getSilenceMs(this);
    }

    // ───────────────────────── 위 줄: 마이크·추천·문구·도구·설정 ─────────────────────────

    private View buildStrip() {
        LinearLayout strip = new LinearLayout(ui);
        strip.setOrientation(LinearLayout.HORIZONTAL);
        strip.setGravity(Gravity.CENTER_VERTICAL);

        LinearLayout mic = new LinearLayout(ui);
        mic.setGravity(Gravity.CENTER);
        micIcon = new ImageView(ui);
        micIcon.setImageResource(R.drawable.ic_mic);
        micIcon.setColorFilter(ui.getColor(R.color.kb_on_accent));
        mic.addView(micIcon, new LinearLayout.LayoutParams(dp(22), dp(22)));
        mic.setContentDescription("말하기");
        mic.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                buzz();
                toggleMic();
            }
        });
        micKey = micPos <= 1 ? mic : null;
        if (micPos == 0) strip.addView(mic, new LinearLayout.LayoutParams(dp(50), LinearLayout.LayoutParams.MATCH_PARENT));

        FrameLayout middle = new FrameLayout(ui);
        middleScroll = new HorizontalScrollView(ui);
        middleScroll.setHorizontalScrollBarEnabled(false);
        middleScroll.setOverScrollMode(View.OVER_SCROLL_NEVER);
        middleRow = new LinearLayout(ui);
        middleRow.setOrientation(LinearLayout.HORIZONTAL);
        middleScroll.addView(middleRow, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.WRAP_CONTENT, FrameLayout.LayoutParams.MATCH_PARENT));
        middle.addView(middleScroll, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        statusView = new TextView(ui);
        statusView.setTextColor(ui.getColor(R.color.kb_text));
        statusView.setTextSize(TypedValue.COMPLEX_UNIT_SP,
                Store.flagOn(this, "easy_guide", false) || Store.flagOn(this, "big_mode", false) ? 19 : 14);
        statusView.setSingleLine(true);
        statusView.setEllipsize(TextUtils.TruncateAt.START);
        statusView.setGravity(Gravity.CENTER_VERTICAL);
        statusView.setPadding(dp(8), 0, dp(8), 0);
        statusView.setVisibility(View.GONE);
        middle.addView(statusView, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
        strip.addView(middle, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.MATCH_PARENT, 1f));

        if (!numbersOnTop && !stripHidden) {
            TextView menu = stripButton("☰", "메뉴", new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    buzz();
                    toggleMenu();
                }
            });
            menu.setOnLongClickListener(new View.OnLongClickListener() {
                @Override
                public boolean onLongClick(View v) {
                    pickKeyboard();
                    return true;
                }
            });
            strip.addView(menu, new LinearLayout.LayoutParams(dp(46), LinearLayout.LayoutParams.MATCH_PARENT));
        }
        if (micPos == 1) strip.addView(mic, new LinearLayout.LayoutParams(dp(50), LinearLayout.LayoutParams.MATCH_PARENT));
        updateMic();
        return strip;
    }

    /** ☰ 메뉴 열고 닫기. 설정도 이 안에 있다. */
    private void toggleMenu() {
        toolsShowing = !toolsShowing && !phrasesShowing;
        phrasesShowing = false;
        showMiddle();
    }

    /** 위 줄을 평소에 숨기는 설정이면, 말할 때·메뉴·문구·안내를 보일 때만 위 줄을 꺼낸다. */
    private void updateStripVisibility() {
        if (stripView == null) return;
        boolean show = !stripHidden || toolsShowing || phrasesShowing || wantListening || statusShowing || fixShowing || reviewShowing;
        if (shared() && fieldKind != FIELD_FREE) show = true;   // 동의서·설문 칸 안내·빠른 단추
        if (micBarShowing) show = false;      // 작은 마이크 바에서는 위 줄도 숨겨 화면을 넓게
        int v = show ? View.VISIBLE : View.GONE;
        if (stripView.getVisibility() != v) stripView.setVisibility(v);
    }

    /** 위 줄이 숨어 있고 숫자 줄도 없으면, 자판 맨 아래 줄에 ☰를 둔다. */
    private boolean menuOnBottom() {
        return stripHidden && !numbersOnTop;
    }

    private void pickKeyboard() {
        InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
        if (imm != null) imm.showInputMethodPicker();
    }

    private TextView stripButton(String label, String description, View.OnClickListener listener) {
        TextView b = new TextView(ui);
        b.setText(label);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 19);
        b.setTextColor(ui.getColor(R.color.kb_text_sub));
        b.setGravity(Gravity.CENTER);
        b.setBackgroundResource(R.drawable.key_func_bg);
        b.setContentDescription(description);
        b.setOnClickListener(listener);
        return b;
    }

    private TextView chip(String title, View.OnClickListener listener) {
        TextView chip = new TextView(ui);
        chip.setText(title);
        chip.setSingleLine(true);
        chip.setMaxEms(10);
        chip.setEllipsize(TextUtils.TruncateAt.END);
        chip.setGravity(Gravity.CENTER);
        chip.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        chip.setTextColor(ui.getColor(R.color.kb_text));
        chip.setBackgroundResource(R.drawable.key_bg);
        chip.setPadding(dp(14), 0, dp(14), 0);
        chip.setMinWidth(dp(60));
        chip.setLayoutParams(new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.MATCH_PARENT));
        chip.setOnClickListener(listener);
        return chip;
    }

    /** 위 줄 가운데: 도구 > 추천 단어 > 자주 쓰는 문구 순으로 보여 준다. */
    private void showMiddle() {
        if (middleRow == null) return;
        statusShowing = false;
        statusView.setVisibility(View.GONE);
        middleScroll.setVisibility(View.VISIBLE);
        middleRow.removeAllViews();
        middleScroll.scrollTo(0, 0);
        updateStripVisibility();
        if (reviewShowing && !toolsShowing) {
            showReviewChips();
            return;
        }
        if (fixShowing && !toolsShowing) {
            showFixChips();
            return;
        }
        if (toolsShowing) {
            middleRow.addView(chip("✓ 맞춤법 검사", new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    buzz();
                    toolsShowing = false;
                    showMiddle();
                    checkAll(false);
                }
            }));
            middleRow.addView(chip("✓ 하나씩 검사", new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    buzz();
                    toolsShowing = false;
                    showMiddle();
                    checkAll(true);
                }
            }));
            middleRow.addView(chip(secureMode ? "🔓 보안 모드 끄기" : "🔒 보안 모드", new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    buzz();
                    toolsShowing = false;
                    setSecure(!secureMode);
                }
            }));
            if (stripHidden) {
                middleRow.addView(chip("💬 문구", new View.OnClickListener() {
                    @Override
                    public void onClick(View v) {
                        buzz();
                        toolsShowing = false;
                        phrasesShowing = true;
                        showMiddle();
                    }
                }));
            }
            addTool("😊 이모티콘", PAGE_EMOJI);
            if (!shared()) addTool("📋 클립보드", PAGE_CLIP);
            addTool("✎ 편집", PAGE_EDIT);
            middleRow.addView(chip("📷 찍어서 넣기", new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    buzz();
                    toolsShowing = false;
                    commitAll();
                    showMiddle();
                    if (secureMode) {
                        showIdle("보안 모드에서는 쓸 수 없습니다");
                        return;
                    }
                    Intent intent = new Intent(VoiceKeyboardService.this, CaptureActivity.class);
                    intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
                    startActivity(intent);
                }
            }));
            middleRow.addView(chip("🧮 계산기", new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    buzz();
                    toolsShowing = false;
                    commitAll();
                    page = PAGE_CALC;
                    buildKeys();
                    showCalc();
                }
            }));
            if (Store.isAiOn(this) && !Store.getAiKey(this).isEmpty() && !shared()) {
                String[] aiLabels = {"✨ AI 교정", "✍ 다듬기", "📧 메일체", "🌐 영어로"};
                final int[] aiModes = {AiClient.FIX, AiClient.POLISH, AiClient.MAIL, AiClient.ENGLISH};
                for (int i = 0; i < aiLabels.length; i++) {
                    final int mode = aiModes[i];
                    middleRow.addView(chip(aiLabels[i], new View.OnClickListener() {
                        @Override
                        public void onClick(View v) {
                            buzz();
                            toolsShowing = false;
                            showMiddle();
                            aiRun(mode, null, true);
                        }
                    }));
                }
            }
            middleRow.addView(chip("📅 오늘", new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    buzz();
                    toolsShowing = false;
                    showMiddle();
                    beforeKey();
                    commitAll();
                    InputConnection ic = getCurrentInputConnection();
                    if (ic != null) ic.commitText(Store.fill("{오늘}"), 1);
                    wordBufValid = false;
                    scheduleAfterInput();
                }
            }));
            middleRow.addView(chip(Store.getOneHand(this) == 0 ? "⇔ 한 손" : "⇔ 두 손", new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    buzz();
                    toolsShowing = false;
                    Store.setOneHand(VoiceKeyboardService.this, Store.getOneHand(VoiceKeyboardService.this) == 0 ? 2 : 0);
                    setInputView(onCreateInputView());
                }
            }));
            if (!shared()) middleRow.addView(chip("⚙ 설정", new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    buzz();
                    toolsShowing = false;
                    showMiddle();
                    openSettings();
                }
            }));
            middleRow.addView(chip("⌨ 키보드 바꾸기", new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    buzz();
                    toolsShowing = false;
                    showMiddle();
                    pickKeyboard();
                }
            }));
            return;
        }
        if (!suggestions.isEmpty() && !phrasesShowing) {
            for (final String w : suggestions) {
                TextView c = chip(w, new View.OnClickListener() {
                    @Override
                    public void onClick(View v) {
                        buzz();
                        applySuggestion(w);
                    }
                });
                c.setOnLongClickListener(new View.OnLongClickListener() {
                    @Override
                    public boolean onLongClick(View v) {
                        final Words wd = words;
                        work(new Runnable() {
                            @Override
                            public void run() {
                                wd.forget(w);
                            }
                        });
                        suggestions = new ArrayList<>();
                        setStatus("'" + w + "'을(를) 추천에서 지웠습니다");
                        handler.postDelayed(clearStatus, 1500);
                        return true;
                    }
                });
                c.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
                middleRow.addView(c);
            }
            return;
        }
        if (!phrasesShowing && contextChips()) return;
        if ((numbersOnTop || stripHidden) && !phrasesShowing) return;
        List<String[]> phrases = Store.getList(this, Store.PHRASES);
        if (phrases.isEmpty()) {
            middleRow.addView(chip("설정에서 자주 쓰는 문구를 등록하세요", new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    openSettings();
                }
            }));
            return;
        }
        // 이 앱에서 자주 쓴 문구를 앞으로 (카톡은 카톡대로, 문자·메일은 그대로)
        final java.util.Map<String, Integer> use = new java.util.HashMap<>();
        for (String[] p : phrases) use.put(p[1], Store.phraseUse(this, fieldPkg, p[1]));
        List<String[]> ordered = new ArrayList<>(phrases);
        Collections.sort(ordered, new Comparator<String[]>() {
            @Override
            public int compare(String[] a, String[] b) {
                return use.get(b[1]) - use.get(a[1]);
            }
        });
        for (final String[] p : ordered) {
            String title = p[0].trim().isEmpty() ? p[1] : p[0];
            middleRow.addView(chip(title, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    buzz();
                    beforeKey();
                    commitAll();
                    InputConnection ic = getCurrentInputConnection();
                    if (ic != null) ic.commitText(Store.fill(p[1]), 1);
                    wordBufValid = false;
                    if (!secureMode) Store.addPhraseUse(VoiceKeyboardService.this, fieldPkg, p[1]);
                    if (phrasesShowing) {
                        phrasesShowing = false;
                        showMiddle();
                    }
                    scheduleAfterInput();
                }
            }));
        }
    }

    private void addTool(String title, final int target) {
        middleRow.addView(chip(title, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                buzz();
                toolsShowing = false;
                commitAll();
                page = target;
                buildKeys();
                showMiddle();
            }
        }));
    }

    private void setStatus(CharSequence text) {
        if (statusView == null) return;
        statusShowing = true;
        handler.removeCallbacks(clearStatus);
        statusView.setText(text);
        statusView.setVisibility(View.VISIBLE);
        middleScroll.setVisibility(View.GONE);
        updateStripVisibility();
    }

    private void showIdle(String message) {
        updateMic();
        if (micOnly && !micOnlyKeys) setBigHint(message);
        if (returnArmed && !wantListening && !sessionActive) {
            returnArmed = false;
            if (heardAny) {
                setBigHint("이전 키보드로 돌아갑니다… (마이크를 누르면 계속 말하기)");
                handler.postDelayed(goBack, 900);
            }
        }
        if (message != null) {
            setStatus(message);
            handler.postDelayed(clearStatus, 3000);
        } else {
            showMiddle();
        }
    }

    private void updateMic() {
        updateStripVisibility();
        if (micKeyOnBoard != null && keysArea != null) {
            micKeyOnBoard.accent = wantListening;
            micKeyOnBoard.label = wantListening ? "■" : "🎤";
            keysArea.invalidate();
        }
        if (bigMicBox != null) {
            bigMicBox.setBackgroundResource(wantListening ? R.drawable.key_mic_on : R.drawable.key_mic);
            if (!wantListening && bigMic != null) {
                bigMic.setScaleX(1f);
                bigMic.setScaleY(1f);
            }
            if (micOnly && !micOnlyKeys && wantListening) setBigHint(null);
        }
        if (barMicBox != null) {
            barMicBox.setBackgroundResource(wantListening ? R.drawable.key_mic_on : R.drawable.key_mic);
            if (!wantListening && barMic != null) {
                barMic.setScaleX(1f);
                barMic.setScaleY(1f);
            }
        }
        if (micKey == null) return;
        micKey.setBackgroundResource(wantListening ? R.drawable.key_mic_on : R.drawable.key_mic);
        if (!wantListening) {
            micIcon.setScaleX(1f);
            micIcon.setScaleY(1f);
        }
    }

    /** 한 손 모드의 옆 칸: 반대쪽으로 옮기기, 원래대로. */
    private View buildOneHandSide() {
        LinearLayout side = new LinearLayout(ui);
        side.setOrientation(LinearLayout.VERTICAL);
        side.setGravity(Gravity.CENTER);
        TextView swap = stripButton(builtOneHand == 1 ? "▶" : "◀", "반대쪽으로", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                buzz();
                Store.setOneHand(VoiceKeyboardService.this, builtOneHand == 1 ? 2 : 1);
                setInputView(onCreateInputView());
            }
        });
        TextView full = stripButton("⤢", "원래대로", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                buzz();
                Store.setOneHand(VoiceKeyboardService.this, 0);
                setInputView(onCreateInputView());
            }
        });
        side.addView(swap, new LinearLayout.LayoutParams(dp(52), dp(60)));
        side.addView(full, new LinearLayout.LayoutParams(dp(52), dp(60)));
        return side;
    }

    // ───────────────────────── 자판 만들기 ─────────────────────────

    private void buildKeys() {
        if (keysArea == null) return;
        keysArea.clearRows();
        spaceKey = null;
        micKeyOnBoard = null;
        boolean clip = page == PAGE_CLIP;
        clipPanel.setVisibility(clip ? View.VISIBLE : View.GONE);
        keysArea.setVisibility(clip ? View.INVISIBLE : View.VISIBLE);
        if (clip) {
            buildClipPanel();
        } else if (page == PAGE_SYM1) {
            symbolsPage1();
        } else if (page == PAGE_SYM2) {
            symbolsPage2();
        } else if (page == PAGE_EMOJI) {
            emojiPage();
        } else if (page == PAGE_NUM) {
            numPad();
        } else if (page == PAGE_CALC) {
            calcPad();
        } else if (page == PAGE_EDIT) {
            editPage();
        } else {
            if (numbersOnTop) numberRow();
            if (lang == LANG_KO && cjiLayout) {
                cheonjiin();
            } else if (lang == LANG_KO) {
                koreanQwerty();
            } else {
                englishQwerty();
            }
        }
        int rows = clip ? 4 : Math.max(4, keysArea.rowCount());
        ViewGroup.LayoutParams lp = keysHolder.getLayoutParams();
        int h = dp(ROW_DP[Math.max(0, Math.min(3, builtHeight))]) * rows;
        if (lp != null && lp.height != h) {
            lp.height = h;
            keysHolder.setLayoutParams(lp);
        }
        keysArea.refresh();
    }

    private KeyboardView.Row row() {
        return keysArea.newRow();
    }

    private KeyboardView.Key key(KeyboardView.Row r, String label, float weight, boolean func, String action) {
        KeyboardView.Key k = r.add(label, action, weight, func);
        k.preview = !func && isCharAction(action);
        return k;
    }

    private void backspaceKey(KeyboardView.Row r, float weight) {
        r.add("⌫", "del", weight, true).textSp = 20;
    }

    private void enterKey(KeyboardView.Row r, float weight) {
        r.add(enterLabel(), "enter", weight, true);
    }

    /** 마이크 자리를 '숫자키(!#1) 옆'으로 고르면 자판 맨 아래 줄 숫자키 바로 옆에 마이크 키를 둔다. */
    private void menuKeyIfAny(KeyboardView.Row r, float weight) {
        if (!menuOnBottom()) return;
        r.add("☰", "menu", weight, true).textSp = 18;
    }

    private void micKeyIfAny(KeyboardView.Row r, float weight) {
        if (micPos != 2) return;
        micKeyOnBoard = r.add(wantListening ? "■" : "🎤", "mic", weight, true);
        micKeyOnBoard.accent = wantListening;
        micKeyOnBoard.textSp = 18;
    }

    private void spaceBar(KeyboardView.Row r, float weight) {
        spaceText = spaceLabel();
        spaceKey = r.add(spaceText, "space", weight, false);
        spaceKey.textSp = 13;
    }

    private String spaceLabel() {
        return (secureMode ? "🔒 " : "◀말하기   ") + (lang == LANG_KO ? "한국어" : "English") + "   한/영▶";
    }

    private String enterLabel() {
        switch (enterAction(getCurrentInputEditorInfo())) {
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

    private void numberRow() {
        KeyboardView.Row r = row();
        for (char c : "1234567890".toCharArray()) key(r, String.valueOf(c), 1, false, "t:" + c);
        r.add("☰", "menu", 1.1f, true).textSp = 18;
    }

    private void cheonjiin() {
        String[][] keys = {
                {"ㅣ", "st:I", "1"}, {"ㆍ", "st:A", "2"}, {"ㅡ", "st:U", "3"}, null,
                {"ㄱㅋ", "cji:0", "4"}, {"ㄴㄹ", "cji:1", "5"}, {"ㄷㅌ", "cji:2", "6"}, null,
                {"ㅂㅍ", "cji:3", "7"}, {"ㅅㅎ", "cji:4", "8"}, {"ㅈㅊ", "cji:5", "9"}, {".,?!", "punct", null},
        };
        KeyboardView.Row r = null;
        for (int i = 0; i < keys.length; i++) {
            if (i % 4 == 0) r = row();
            if (keys[i] == null) {
                if (i == 3) backspaceKey(r, 1);
                else enterKey(r, 1);
                continue;
            }
            key(r, keys[i][0], 1, false, keys[i][1]).hint = numbersOnTop ? null : keys[i][2];
        }
        KeyboardView.Row r4 = row();
        int extras = (micPos == 2 ? 1 : 0) + (menuOnBottom() ? 1 : 0);
        // 숫자키 옆에 ☰·마이크를 붙이면 반 칸씩 나눠 쓰고, 둘 다면 띄어쓰기에서 반 칸을 가져온다.
        key(r4, "!#1", extras == 0 ? 1 : 0.5f, true, "sym");
        menuKeyIfAny(r4, 0.5f);
        micKeyIfAny(r4, 0.5f);
        key(r4, "ㅇㅁ", 1, false, "cji:6").hint = numbersOnTop ? null : "0";
        spaceBar(r4, extras == 2 ? 1.5f : 2);
    }

    private void koreanQwerty() {
        boolean s = shift > 0;
        // 숫자 줄을 켜 두면 삼성 키보드처럼 길게 눌러 쌍자음·ㅒ·ㅖ, 아니면 길게 눌러 숫자.
        letterRow(s ? "ㅃㅉㄸㄲㅆㅛㅕㅑㅒㅖ" : "ㅂㅈㄷㄱㅅㅛㅕㅑㅐㅔ", 0,
                numbersOnTop ? (s ? null : "ㅃㅉㄸㄲㅆ   ㅒㅖ") : "1234567890");
        letterRow("ㅁㄴㅇㄹㅎㅗㅓㅏㅣ", 0.5f, "@#₩_&-+()");
        KeyboardView.Row r3 = row();
        shiftKey(r3);
        String row3 = "ㅋㅌㅊㅍㅠㅜㅡ";
        String hints = "*\"':;!?";
        for (int i = 0; i < row3.length(); i++) {
            key(r3, String.valueOf(row3.charAt(i)), 1, false, "k:" + row3.charAt(i)).hint = String.valueOf(hints.charAt(i));
        }
        backspaceKey(r3, 1.5f);
        bottomRow();
    }

    private void englishQwerty() {
        boolean up = shift > 0;
        letterRow(up ? "QWERTYUIOP" : "qwertyuiop", 0, numbersOnTop ? null : "1234567890");
        letterRow(up ? "ASDFGHJKL" : "asdfghjkl", 0.5f, "@#$_&-+()");
        KeyboardView.Row r3 = row();
        shiftKey(r3);
        String row3 = up ? "ZXCVBNM" : "zxcvbnm";
        String hints = "*\"':;!?";
        for (int i = 0; i < row3.length(); i++) {
            key(r3, String.valueOf(row3.charAt(i)), 1, false, "e:" + row3.charAt(i)).hint = String.valueOf(hints.charAt(i));
        }
        backspaceKey(r3, 1.5f);
        bottomRow();
    }

    private void shiftKey(KeyboardView.Row r) {
        KeyboardView.Key k = key(r, shift == 2 ? "⇪" : "⇧", 1.5f, true, "shift");
        k.accent = shift > 0;
        k.textSp = 20;
    }

    /** 글자 한 줄. 양옆 여백(side)을 두어 윗줄과 칸이 반 칸씩 엇갈리게 한다. 구석 글자(hints)는 길게 누르면 들어간다. */
    private void letterRow(String letters, float side, String hints) {
        KeyboardView.Row r = row();
        if (side > 0) r.space(side);
        String prefix = lang == LANG_KO ? "k:" : "e:";
        for (int i = 0; i < letters.length(); i++) {
            KeyboardView.Key k = key(r, String.valueOf(letters.charAt(i)), 1, false, prefix + letters.charAt(i));
            if (hints != null && i < hints.length() && hints.charAt(i) != ' ') k.hint = String.valueOf(hints.charAt(i));
        }
        if (side > 0) r.space(side);
    }

    private void bottomRow() {
        KeyboardView.Row r4 = row();
        key(r4, "!#1", 1.5f, true, "sym");
        menuKeyIfAny(r4, 1);
        micKeyIfAny(r4, 1);
        key(r4, ",", 1, false, "t:,");
        spaceBar(r4, 5 - (micPos == 2 ? 1 : 0) - (menuOnBottom() ? 1 : 0));
        key(r4, ".", 1, false, "t:.");
        enterKey(r4, 1.5f);
    }

    private void symbolsPage1() {
        textRow("1234567890");
        textRow("@#₩%&*-+()");
        KeyboardView.Row r3 = row();
        key(r3, "1/2", 1.5f, true, "page2");
        for (char c : "!\"':;/?".toCharArray()) key(r3, String.valueOf(c), 1, false, "t:" + c);
        backspaceKey(r3, 1.5f);
        symbolsBottom();
    }

    private void symbolsPage2() {
        textRow("~`|•√π÷×¶∆");
        textRow("£¥€$^°={}\\");
        KeyboardView.Row r3 = row();
        key(r3, "2/2", 1.5f, true, "page1");
        for (char c : "_[]<>♡…".toCharArray()) key(r3, String.valueOf(c), 1, false, "t:" + c);
        backspaceKey(r3, 1.5f);
        symbolsBottom();
    }

    private void textRow(String chars) {
        KeyboardView.Row r = row();
        for (char c : chars.toCharArray()) key(r, String.valueOf(c), 1, false, "t:" + c);
    }

    private boolean numFieldNow() {
        EditorInfo info = getCurrentInputEditorInfo();
        int cls = info == null ? 0 : info.inputType & InputType.TYPE_MASK_CLASS;
        return cls == InputType.TYPE_CLASS_NUMBER || cls == InputType.TYPE_CLASS_PHONE
                || cls == InputType.TYPE_CLASS_DATETIME;
    }

    /** ⌫를 왼쪽으로 민 만큼 낱말 단위로 지운다 (누를 때 지운 한 글자에 이어서). */
    private void deleteWords(int n) {
        commitAll();
        InputConnection ic = getCurrentInputConnection();
        if (ic == null) return;
        CharSequence before = ic.getTextBeforeCursor(400, 0);
        if (before == null || before.length() == 0) return;
        int i = before.length();
        for (int w = 0; w < n && i > 0; w++) {
            while (i > 0 && Character.isWhitespace(before.charAt(i - 1))) i--;
            int start = i;
            while (i > 0 && Words.isWordChar(before.charAt(i - 1))) i--;
            if (i == start && i > 0) i--; // 문장부호 하나
        }
        int len = before.length() - i;
        if (len <= 0) return;
        lastEditAt = SystemClock.uptimeMillis();
        ic.deleteSurroundingText(len, 0);
        lastAction = "del";
        scheduleAfterInput();
    }

    /** 계산기 자판: 식은 위 줄에 보이고, '넣기'로 결과를 입력칸에 넣는다. */
    private void calcPad() {
        String[][] grid = {
                {"7", "8", "9", "÷", "⌫"},
                {"4", "5", "6", "×", "C"},
                {"1", "2", "3", "−", "( )"},
                {"0", ".", "%", "+", "="},
        };
        String[][] act = {
                {"7", "8", "9", "÷", "del"},
                {"4", "5", "6", "×", "clr"},
                {"1", "2", "3", "−", "par"},
                {"0", ".", "%", "+", "eq"},
        };
        for (int r = 0; r < 4; r++) {
            KeyboardView.Row row = row();
            for (int c = 0; c < 5; c++) {
                boolean digit = Character.isDigit(grid[r][c].charAt(0)) || ".".equals(grid[r][c]);
                KeyboardView.Key k = row.add(grid[r][c], "c:" + act[r][c], 1, !digit);
                k.textSp = 22;
                if ("eq".equals(act[r][c])) k.accent = true;
            }
        }
        KeyboardView.Row r5 = row();
        r5.add(lang == LANG_KO ? "가" : "ABC", "c:back", 1, true);
        r5.add("결과 넣기", "c:ins", 2, true).accent = true;
        r5.add("식까지 넣기", "c:insall", 2, true);
    }

    private void showCalc() {
        String expr = calcExpr.toString();
        String result = Calc.eval(expr);
        String text = expr.isEmpty() ? "🧮 계산기: 숫자를 눌러 식을 만드세요"
                : "🧮 " + expr + (result != null && !result.equals(expr) ? "   = " + result : "");
        setStatus(text);
    }

    private void calcKey(String a) {
        String expr = calcExpr.toString();
        switch (a) {
            case "del":
                if (calcExpr.length() > 0) calcExpr.setLength(calcExpr.length() - 1);
                break;
            case "clr":
                calcExpr.setLength(0);
                break;
            case "par": {
                int open = 0;
                for (int i = 0; i < expr.length(); i++) {
                    if (expr.charAt(i) == '(') open++;
                    else if (expr.charAt(i) == ')') open--;
                }
                char last = expr.isEmpty() ? ' ' : expr.charAt(expr.length() - 1);
                boolean afterValue = Character.isDigit(last) || last == ')' || last == '%';
                calcExpr.append(open > 0 && afterValue ? ")" : afterValue ? "×(" : "(");
                break;
            }
            case "eq": {
                String r = Calc.eval(expr);
                if (r != null) {
                    calcExpr.setLength(0);
                    calcExpr.append(r);
                } else if (!expr.isEmpty()) {
                    setStatus("🧮 식을 계산할 수 없습니다");
                    return;
                }
                break;
            }
            case "ins":
            case "insall": {
                String r = Calc.eval(expr);
                InputConnection ic = getCurrentInputConnection();
                if (ic != null && !expr.isEmpty()) {
                    String out = r == null ? expr : "insall".equals(a) && !r.equals(expr) ? expr + " = " + r : r;
                    ic.commitText(out, 1);
                    wordBufValid = false;
                }
                break;
            }
            case "back":
                page = PAGE_LETTERS;
                buildKeys();
                showMiddle();
                return;
            default:
                // 연산 기호를 이어 누르면 앞의 기호를 바꾼다.
                boolean op = "÷×−+".contains(a);
                if (op && !expr.isEmpty() && "÷×−+".indexOf(expr.charAt(expr.length() - 1)) >= 0) {
                    calcExpr.setLength(calcExpr.length() - 1);
                }
                if (op && expr.isEmpty() && !"−".equals(a)) break;
                calcExpr.append(a);
                break;
        }
        showCalc();
    }

    /** 숫자 칸 전용 큰 숫자판 (전화번호·금액·날짜). */
    private void numPad() {
        String extra = numKind == 1 ? "-" : numKind == 2 ? "-" : ",";
        String last = numKind == 1 ? "+" : numKind == 2 ? ":" : ".";
        String[][] rows = {{"1", "2", "3"}, {"4", "5", "6"}, {"7", "8", "9"}};
        for (int i = 0; i < 3; i++) {
            KeyboardView.Row r = row();
            for (String d : rows[i]) key(r, d, 1, false, "t:" + d).textSp = 26;
            if (i == 0) backspaceKey(r, 1);
            else if (i == 1) key(r, extra, 1, true, "t:" + extra).textSp = 24;
            else enterKey(r, 1);
        }
        KeyboardView.Row r4 = row();
        key(r4, "!#1", 1, true, "sym");
        key(r4, "0", 1, false, "t:0").textSp = 26;
        key(r4, last, 1, true, "t:" + last).textSp = 24;
        spaceBar(r4, 1);
    }

    private void symbolsBottom() {
        KeyboardView.Row r4 = row();
        if (numFieldNow()) key(r4, "123", 1.5f, true, "numpad");
        else key(r4, lang == LANG_KO ? "가" : "ABC", 1.5f, true, "letters");
        micKeyIfAny(r4, 1);
        key(r4, ",", 1, false, "t:,");
        spaceBar(r4, micPos == 2 ? 4 : 5);
        key(r4, ".", 1, false, "t:.");
        enterKey(r4, 1.5f);
    }

    // ── 이모티콘 화면

    private String[] emojiList() {
        if (emojiGroup == 0) return Store.getStrings(this, "recent_emoji").toArray(new String[0]);
        return Emoji.GROUPS[emojiGroup];
    }

    private void emojiPage() {
        String[] list = emojiList();
        int pages = Math.max(1, (list.length + EMOJI_PER_PAGE - 1) / EMOJI_PER_PAGE);
        emojiPage = Math.max(0, Math.min(emojiPage, pages - 1));
        int start = emojiPage * EMOJI_PER_PAGE;
        for (int r = 0; r < 3; r++) {
            KeyboardView.Row row = row();
            int cols = r < 2 ? 8 : 6;
            for (int c = 0; c < cols; c++) {
                int i = start + r * 8 + c;
                if (i < list.length) {
                    KeyboardView.Key k = row.add(list[i], "em:" + list[i], 1, false);
                    k.textSp = 24;
                    k.preview = true;
                } else {
                    row.space(1);
                }
            }
            if (r == 2) {
                row.add("◀", emojiPage > 0 ? "emprev" : "", 1, true);
                row.add("▶", emojiPage < pages - 1 ? "emnext" : "", 1, true);
            }
        }
        if (emojiGroup == 0 && list.length == 0) {
            setStatus("최근 쓴 이모티콘이 없습니다. 아래에서 묶음을 고르세요");
            handler.postDelayed(clearStatus, 2500);
        }
        KeyboardView.Row bottom = row();
        bottom.add(lang == LANG_KO ? "가" : "ABC", "letters", 1.4f, true);
        for (int g = 0; g < Emoji.TABS.length; g++) {
            KeyboardView.Key k = bottom.add(Emoji.TABS[g], "emtab:" + g, 1, g != emojiGroup);
            k.textSp = 19;
        }
        backspaceKey(bottom, 1.4f);
    }

    // ── 텍스트 편집 화면

    private void editPage() {
        String[][] grid = {
                {"줄 처음", "nav:home"}, {"▲", "nav:up"}, {"줄 끝", "nav:end"}, {"전체 선택", "ed:all"},
                {"◀", "nav:left"}, {selectMode ? "선택\n켜짐" : "선택", "ed:select"}, {"▶", "nav:right"}, {"복사", "ed:copy"},
                {"◀ 단어", "nav:wordl"}, {"▼", "nav:down"}, {"단어 ▶", "nav:wordr"}, {"잘라내기", "ed:cut"},
        };
        KeyboardView.Row r = null;
        for (int i = 0; i < grid.length; i++) {
            if (i % 4 == 0) r = row();
            boolean arrow = grid[i][1].startsWith("nav:");
            KeyboardView.Key k = r.add(grid[i][0], grid[i][1], 1, !arrow);
            if (arrow) k.textSp = grid[i][0].length() == 1 ? 20 : 15;
            if ("ed:select".equals(grid[i][1])) k.accent = selectMode;
        }
        KeyboardView.Row r4 = row();
        r4.add(lang == LANG_KO ? "가" : "ABC", "letters", 1, true);
        backspaceKey(r4, 1);
        r4.add("붙여넣기", "ed:paste", 2, true);
    }

    // ── 클립보드 화면

    private void buildClipPanel() {
        clipPanel.removeAllViews();
        rememberClip();
        LinearLayout list = new LinearLayout(ui);
        list.setOrientation(LinearLayout.VERTICAL);
        LinearLayout head = new LinearLayout(ui);
        head.setOrientation(LinearLayout.HORIZONTAL);
        head.addView(stripButton(lang == LANG_KO ? "가" : "ABC", "자판으로", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                buzz();
                page = PAGE_LETTERS;
                buildKeys();
            }
        }), new LinearLayout.LayoutParams(dp(64), dp(44)));
        final List<String> clips = Store.getStrings(this, "clips");
        TextView title = new TextView(ui);
        title.setText(Store.isClipOn(this)
                ? "누르면 붙여넣기 · 📌 고정 · ✕ 지우기"
                : "클립보드 기록이 꺼져 있습니다 (앱 설정에서 켜기)");
        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        title.setTextColor(ui.getColor(R.color.kb_text_sub));
        title.setGravity(Gravity.CENTER_VERTICAL);
        title.setPadding(dp(10), 0, dp(10), 0);
        head.addView(title, new LinearLayout.LayoutParams(0, dp(44), 1f));
        TextView clear = stripButton("모두 지우기", "모두 지우기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                buzz();
                Store.setStrings(VoiceKeyboardService.this, "clips", new ArrayList<String>());
                buildClipPanel();
            }
        });
        clear.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        head.addView(clear, new LinearLayout.LayoutParams(dp(92), dp(44)));
        list.addView(head);
        final List<String> pins = Store.getStrings(this, "clip_pins");
        clips.removeAll(pins);
        if (clips.isEmpty() && pins.isEmpty()) {
            TextView empty = new TextView(ui);
            empty.setText("복사한 글이 여기에 모입니다. 📌를 누르면 맨 위에 고정됩니다.");
            empty.setTextColor(ui.getColor(R.color.kb_text_sub));
            empty.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
            empty.setGravity(Gravity.CENTER);
            list.addView(empty, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(120)));
        }
        for (String clip : pins) list.addView(clipRow(clip, true));
        for (String clip : clips) list.addView(clipRow(clip, false));
        clipPanel.addView(list);
    }

    /** 클립보드 한 줄: 누르면 붙여넣기, 📌 고정·풀기, ✕ 지우기. 고정한 글은 밀려나지 않는다. */
    private View clipRow(final String clip, final boolean pinned) {
        LinearLayout line = new LinearLayout(ui);
        line.setOrientation(LinearLayout.HORIZONTAL);
        line.setGravity(Gravity.CENTER_VERTICAL);
        TextView item = new TextView(ui);
        item.setText((pinned ? "📌 " : "") + clip.replace('\n', ' '));
        item.setMaxLines(2);
        item.setEllipsize(TextUtils.TruncateAt.END);
        item.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        item.setTextColor(ui.getColor(R.color.kb_text));
        item.setGravity(Gravity.CENTER_VERTICAL);
        item.setPadding(dp(14), dp(8), dp(8), dp(8));
        item.setMinHeight(dp(52));
        item.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                buzz();
                commitAll();
                InputConnection ic = getCurrentInputConnection();
                if (ic != null) ic.commitText(clip, 1);
                wordBufValid = false;
            }
        });
        line.addView(item, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        TextView pin = stripButton(pinned ? "풀기" : "📌", pinned ? "고정 풀기" : "고정", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                buzz();
                List<String> pins = Store.getStrings(VoiceKeyboardService.this, "clip_pins");
                List<String> clips = Store.getStrings(VoiceKeyboardService.this, "clips");
                if (pinned) {
                    pins.remove(clip);
                    clips.remove(clip);
                    clips.add(0, clip);
                    while (clips.size() > MAX_CLIPS) clips.remove(clips.size() - 1);
                } else {
                    clips.remove(clip);
                    pins.remove(clip);
                    pins.add(0, clip);
                    while (pins.size() > 20) pins.remove(pins.size() - 1);
                }
                Store.setStrings(VoiceKeyboardService.this, "clip_pins", pins);
                Store.setStrings(VoiceKeyboardService.this, "clips", clips);
                buildClipPanel();
            }
        });
        pin.setTextSize(TypedValue.COMPLEX_UNIT_SP, pinned ? 13 : 17);
        line.addView(pin, new LinearLayout.LayoutParams(dp(48), dp(48)));
        TextView del = stripButton("✕", "지우기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                buzz();
                String key = pinned ? "clip_pins" : "clips";
                List<String> now = Store.getStrings(VoiceKeyboardService.this, key);
                now.remove(clip);
                Store.setStrings(VoiceKeyboardService.this, key, now);
                buildClipPanel();
            }
        });
        line.addView(del, new LinearLayout.LayoutParams(dp(48), dp(48)));
        line.setBackgroundResource(R.drawable.key_bg);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, dp(2), 0, dp(2));
        line.setLayoutParams(lp);
        return line;
    }

    /** 지금 클립보드에 있는 글을 기록에 더한다 (휴대폰 안에만 저장, 민감한 글로 표시된 것은 빼기). */
    private void rememberClip() {
        if (Store.flagOn(this, "shared_device", false)) return;   // 공용 기기는 복사한 글을 모아 두지 않는다
        if (clipboard == null || !Store.isClipOn(this)) return;
        try {
            ClipData clip = clipboard.getPrimaryClip();
            if (clip == null || clip.getItemCount() == 0) return;
            ClipDescription desc = clip.getDescription();
            if (desc != null) {
                PersistableBundle extras = desc.getExtras();
                if (extras != null && extras.getBoolean("android.content.extra.IS_SENSITIVE", false)) return;
            }
            CharSequence t = clip.getItemAt(0).coerceToText(this);
            if (t == null) return;
            String text = t.toString();
            if (text.trim().isEmpty() || text.length() > 5000) return;
            if (secureMode || Store.getStrings(this, "clip_pins").contains(text)) return;
            List<String> clips = Store.getStrings(this, "clips");
            clips.remove(text);
            clips.add(0, text);
            while (clips.size() > MAX_CLIPS) clips.remove(clips.size() - 1);
            Store.setStrings(this, "clips", clips);
        } catch (RuntimeException ignored) {
        }
    }

    // ───────────────────────── 키 누름 ─────────────────────────

    /** 키를 누르는 순간과 떼는 순간을 받는다. 글자 키는 누르는 순간 바로 들어가 반응이 빠르다. */
    private final KeyboardView.Listener keyListener = new KeyboardView.Listener() {
        @Override
        public void onPress(KeyboardView.Key k) {
            String a = k.action;
            if ("del".equals(a) || a.startsWith("nav:")) {
                if ("del".equals(a)) {
                    beforeKey();
                    backspace();
                } else {
                    editAction(a);
                }
                repeatAction = a;
                repeatDelay = 60;
                handler.removeCallbacks(repeatRunnable);
                handler.postDelayed(repeatRunnable, 400);
            } else if (isCharAction(a)) {
                onKey(a);
            }
            // 글자를 먼저 넣고 나서 진동·소리를 낸다 (입력이 기다리지 않게).
            buzz();
            click(a);
        }

        @Override
        public KeyboardView.Key prefer(KeyboardView.Key hit, KeyboardView.Key other, float edge) {
            Words wd = words;
            if (wd == null || lang != LANG_KO || cjiLayout || page != PAGE_LETTERS || !typedLogValid) return hit;
            if (hit.action == null || other.action == null || !hit.action.startsWith("k:") || !other.action.startsWith("k:")) return hit;
            String sofar = typedJamo.toString();
            if (sofar.isEmpty()) return hit;
            float a = wd.continuation(sofar, hit.action.charAt(2));
            float b = wd.continuation(sofar, other.action.charAt(2));
            // 경계에 가까울수록, 다른 키 쪽이 훨씬 자연스러울 때만 그 키로 본다.
            float need = 2.5f - (edge - 0.55f) * 2f;
            return b >= a + need ? other : hit;
        }

        @Override
        public void onDrag(KeyboardView.Key k, float dx) {
            if ("del".equals(k.action)) {
                int n = dx < -dp(28) ? 1 + (int) ((-dx - dp(28)) / dp(44)) : 0;
                if (n > 0) handler.removeCallbacks(repeatRunnable);
                if (n != delSwipeWords) {
                    delSwipeWords = n;
                    k.label = n == 0 ? "⌫" : "⌫ " + n;
                    if (n > 0) buzz();
                    keysArea.invalidate();
                }
                return;
            }
            if (k != spaceKey) return;
            if (cursorMode) {
                int steps = (int) (dx / dp(13));
                while (cursorSteps < steps) {
                    editAction("nav:right");
                    cursorSteps++;
                    buzz();
                }
                while (cursorSteps > steps) {
                    editAction("nav:left");
                    cursorSteps--;
                    buzz();
                }
                return;
            }
            float threshold = dp(36);
            String label;
            if (dx > threshold) {
                label = lang == LANG_KO ? "English 로 바꾸기 ▶" : "한국어로 바꾸기 ▶";
            } else if (dx < -threshold) {
                label = wantListening ? "◀ 말하기 멈추기" : "◀ 말하기";
            } else {
                label = spaceText;
            }
            if (!label.equals(k.label)) {
                k.label = label;
                keysArea.invalidate();
            }
        }

        @Override
        public boolean onLongPress(KeyboardView.Key k) {
            if (k == spaceKey) {
                buzz();
                commitAll();
                cursorMode = true;
                cursorSteps = 0;
                k.label = "◀  커서 이동  ▶";
                keysArea.invalidate();
                return true;
            }
            if ("menu".equals(k.action)) {
                buzz();
                pickKeyboard();
                return true;
            }
            if (k.hint == null || !isCharAction(k.action)) return false;
            buzz();
            char h = k.hint.charAt(0);
            if (k.action.startsWith("k:") && h >= 0x3131 && h <= 0x3163) {
                // 쌍자음·이중모음은 글자 조합에 넣는다 (누르는 순간 들어간 홑자모를 바꿔 끼움).
                undoLastChar();
                onKey("k:" + h);
                return true;
            }
            undoLastChar();
            commitAll();
            InputConnection ic = getCurrentInputConnection();
            if (ic != null) ic.commitText(k.hint, 1);
            if (Words.isWordChar(k.hint.charAt(0))) wordBuf.append(k.hint);
            else wordBufValid = false;
            lastAction = "hint";
            if (shift == 1) releaseShift();
            scheduleAfterInput();
            return true;
        }

        @Override
        public void onRelease(KeyboardView.Key k, float dx, boolean cancelled) {
            String a = k.action;
            if ("del".equals(a) || a.startsWith("nav:")) {
                handler.removeCallbacks(repeatRunnable);
                if ("del".equals(a) && delSwipeWords > 0) {
                    int n = delSwipeWords;
                    delSwipeWords = 0;
                    k.label = "⌫";
                    keysArea.invalidate();
                    if (!cancelled) deleteWords(n);
                }
                delSwipeWords = 0;
                return;
            }
            if (k == spaceKey && cursorMode) {
                cursorMode = false;
                k.label = spaceText;
                keysArea.invalidate();
                scheduleAfterInput();
                return;
            }
            if (k == spaceKey) {
                k.label = spaceText;
                keysArea.invalidate();
                if (cancelled) return;
                float threshold = dp(36);
                if (dx > threshold) {
                    buzz();
                    toggleLang();
                } else if (dx < -threshold) {
                    buzz();
                    commitAll();
                    toggleMic();
                } else {
                    onKey("space");
                }
                return;
            }
            if (!cancelled && !isCharAction(a) && !a.isEmpty()) onKey(a);
        }
    };

    /** 누르는 순간 바로 넣는 글자 키인지. */
    private static boolean isCharAction(String a) {
        return a.startsWith("k:") || a.startsWith("e:") || a.startsWith("t:") || a.startsWith("em:")
                || a.startsWith("st:") || a.startsWith("cji:") || "punct".equals(a) || a.startsWith("c:");
    }

    /** 길게 누르기로 바꿀 때, 누르는 순간 넣었던 글자를 되돌린다. */
    private void undoLastChar() {
        if (lastCycled && !seq.isEmpty()) {
            Elem last = seq.get(seq.size() - 1);
            String chars = Hangul.CJI_CONSONANTS[last.key];
            last.cycle = (last.cycle - 1 + chars.length()) % chars.length();
            last.c = chars.charAt(last.cycle);
            lastCycled = false;
            render();
            return;
        }
        backspace();
    }

    /** 키 진동. 기본은 '약하게'로, 짧고 부드럽게 톡 하고 끝난다. */
    private void buzz() {
        if (hapticLevel <= 0 || !hasVibrator || feedback == null) return;
        int level = Math.min(3, hapticLevel);
        if (effects[level] == null) effects[level] = makeEffect();
        final VibrationEffect effect = effects[level];
        if (effect == null) return;
        feedback.post(new Runnable() {
            @Override
            public void run() {
                try {
                    vibrator.vibrate(effect);
                } catch (RuntimeException ignored) {
                }
            }
        });
    }

    private VibrationEffect makeEffect() {
        try {
            VibrationEffect effect;
            if (Build.VERSION.SDK_INT >= 29) {
                // 휴대폰에 미리 맞춰진 짧은 진동을 써서 누르는 즉시 딱 끝나게 한다.
                int id = hapticLevel == 1 ? VibrationEffect.EFFECT_TICK
                        : hapticLevel == 2 ? VibrationEffect.EFFECT_CLICK : VibrationEffect.EFFECT_HEAVY_CLICK;
                effect = VibrationEffect.createPredefined(id);
            } else {
                effect = VibrationEffect.createOneShot(hapticLevel == 1 ? 8 : hapticLevel == 2 ? 12 : 18,
                        VibrationEffect.DEFAULT_AMPLITUDE);
            }
            return effect;
        } catch (RuntimeException e) {
            return null;
        }
    }

    private void click(String action) {
        if (!sound || audio == null || feedback == null) return;
        int fx = AudioManager.FX_KEYPRESS_STANDARD;
        if ("del".equals(action)) fx = AudioManager.FX_KEYPRESS_DELETE;
        else if ("space".equals(action)) fx = AudioManager.FX_KEYPRESS_SPACEBAR;
        else if ("enter".equals(action)) fx = AudioManager.FX_KEYPRESS_RETURN;
        final int effect = fx;
        feedback.post(new Runnable() {
            @Override
            public void run() {
                audio.playSoundEffect(effect, 0.5f);
            }
        });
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

    private void scheduleAfterInput() {
        handler.removeCallbacks(afterInput);
        handler.removeCallbacks(autoShiftTask);
        // 영어 글자를 이어 칠 때는 문장 첫머리가 될 수 없으니, 입력칸 글을 묻지 않는다 (키마다 앱을 기다리지 않게).
        if (autoCap && lang == LANG_EN && !lastAction.startsWith("k:")) handler.postDelayed(autoShiftTask, 40);
        // 빠르게 칠 때는 키 사이에 추천 단어·자동 대문자 계산을 하지 않고, 손이 잠깐 멈췄을 때 한 번만 한다.
        handler.postDelayed(afterInput, 220);
    }

    private void onKey(String action) {
        if (action.startsWith("c:")) {
            calcKey(action.substring(2));
            return;
        }
        if (fixShowing) {
            fixShowing = false;
            showMiddle();
        }
        if (reviewShowing) reviewShowing = false;
        corrActive = false;
        wordEndFromConfirm = pendingWordEnd;
        pendingWordEnd = false;
        beforeKey();
        lastCycled = false;
        InputConnection ic = getCurrentInputConnection();
        if (action.startsWith("st:")) {
            typedLogValid = false;
            cjiStroke(action.charAt(3));
        } else if (action.startsWith("cji:")) {
            typedLogValid = false;
            cjiConsonant(action.charAt(4) - '0');
        } else if (action.startsWith("k:")) {
            logTouch(action);
            seq.add(new Elem(action.charAt(2)));
            lastAction = action;
            render();
            releaseShift();
        } else if (action.startsWith("e:")) {
            logTouch(action);
            commitAll();
            if (ic != null) ic.commitText(action.substring(2), 1);
            wordBuf.append(action.substring(2));
            lastAction = action;
            releaseShift();
        } else if (action.startsWith("t:")) {
            String t = action.substring(2);
            if (t.length() == 1 && !Words.isWordChar(t.charAt(0))) learnWordLater(1, t);
            if (t.length() == 1 && Words.isWordChar(t.charAt(0))) {
                commitAll();
                wordBuf.append(t);
            }
            commitAll();
            if (ic != null) ic.commitText(t, 1);
            lastAction = action;
        } else if (action.startsWith("em:")) {
            commitAll();
            String em = action.substring(3);
            if (ic != null) ic.commitText(em, 1);
            List<String> recent = Store.getStrings(this, "recent_emoji");
            recent.remove(em);
            recent.add(0, em);
            while (recent.size() > MAX_RECENT_EMOJI) recent.remove(recent.size() - 1);
            Store.setStrings(this, "recent_emoji", recent);
            lastAction = action;
        } else if (action.startsWith("emtab:")) {
            emojiGroup = action.charAt(6) - '0';
            emojiPage = 0;
            buildKeys();
        } else if (action.startsWith("ed:")) {
            editAction(action);
        } else {
            switch (action) {
                case "space":
                    space(ic);
                    break;
                case "enter":
                    commitAll();
                    if (!fieldNoLearn && isAfterWord()) {
                        pendingTouch = touchFor("");
                        wordEnd(0, true);
                    }
                    prevWord = null;
                    int act = enterAction(getCurrentInputEditorInfo());
                    if (act != EditorInfo.IME_ACTION_NONE && ic != null) {
                        ic.performEditorAction(act);
                    } else {
                        sendKeyChar('\n');
                    }
                    break;
                case "punct":
                    learnWordLater(1, "punct".equals(lastAction) ? null : String.valueOf(CJI_PUNCT.charAt(0)));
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
                    autoShifted = false;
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
                    selectMode = false;
                    buildKeys();
                    break;
                case "menu":
                    toggleMenu();
                    break;
                case "numpad":
                    page = PAGE_NUM;
                    buildKeys();
                    break;
                case "mic":
                    commitAll();
                    toggleMic();
                    break;
                case "emprev":
                    emojiPage--;
                    buildKeys();
                    break;
                case "emnext":
                    emojiPage++;
                    buildKeys();
                    break;
                default:
                    break;
            }
            if (!"punct".equals(action)) lastAction = action;
        }
        // 낱말을 끊는 키(띄어쓰기·엔터·문장부호·이모티콘 등) 뒤에는 기록을 새로 시작한다.
        // Shift·기호 전환처럼 낱말 중간에 누를 수 있는 키는 그대로 둔다.
        boolean breaks = "space".equals(action) || "enter".equals(action) || "punct".equals(action)
                || action.startsWith("em:") || action.startsWith("ed:")
                || (action.startsWith("t:") && !(action.length() == 3 && Words.isWordChar(action.charAt(2))));
        if (breaks && !pendingWordEnd) resetTyped();
        scheduleAfterInput();
    }

    private void space(InputConnection ic) {
        long now = SystemClock.uptimeMillis();
        if (lang == LANG_KO && cjiLayout && page == PAGE_LETTERS && !seq.isEmpty() && !spaceOnce) {
            commitAll(); // 천지인: 글자 뒤 첫 띄어쓰기는 글자 확정 (낱말 끝 처리는 다음 띄어쓰기 때)
            pendingWordEnd = true;
            return;
        }
        learnWordLater(1, " ");
        commitAll();
        if (ic == null) return;
        // 띄어쓰기를 빠르게 두 번 누르면 마침표와 띄어쓰기.
        if (doubleSpace && now - lastSpaceAt < DOUBLE_SPACE_MS) {
            CharSequence before = ic.getTextBeforeCursor(2, 0);
            if (before != null && before.length() == 2 && before.charAt(1) == ' '
                    && Words.isWordChar(before.charAt(0))) {
                ic.beginBatchEdit();
                ic.deleteSurroundingText(1, 0);
                ic.commitText(". ", 1);
                ic.endBatchEdit();
                lastSpaceAt = 0;
                return;
            }
        }
        ic.commitText(" ", 1);
        lastSpaceAt = now;
    }

    private void releaseShift() {
        if (shift == 1) {
            shift = 0;
            autoShifted = false;
            buildKeys();
        }
    }

    /** 영어 문장의 첫 글자는 대문자로 (문장 끝 뒤, 줄 첫머리, 빈 칸). */
    private void autoShift() {
        if (!autoCap || !fieldCaps || lang != LANG_EN || page != PAGE_LETTERS || shift == 2 || keysArea == null) return;
        InputConnection ic = getCurrentInputConnection();
        if (ic == null) return;
        CharSequence before = ic.getTextBeforeCursor(3, 0);
        boolean want;
        if (before == null || before.length() == 0) {
            want = true;
        } else {
            String b = before.toString();
            want = b.endsWith("\n") || b.matches("(?s).*[.?!]\\s+$");
        }
        if (want && shift == 0) {
            shift = 1;
            autoShifted = true;
            buildKeys();
        } else if (!want && shift == 1 && autoShifted) {
            shift = 0;
            autoShifted = false;
            buildKeys();
        }
    }

    private void toggleLang() {
        commitAll();
        lang = lang == LANG_KO ? LANG_EN : LANG_KO;
        Store.setLang(this, lang);
        if (!fieldEnglish) Store.setAppLang(this, fieldPkg, lang);
        page = PAGE_LETTERS;
        shift = 0;
        autoShifted = false;
        buildKeys();
        scheduleAfterInput();
    }

    private void cjiConsonant(int keyIndex) {
        String chars = Hangul.CJI_CONSONANTS[keyIndex];
        Elem last = seq.isEmpty() ? null : seq.get(seq.size() - 1);
        if (last != null && last.key == keyIndex && ("cji:" + keyIndex).equals(lastAction)) {
            last.cycle = (last.cycle + 1) % chars.length();
            last.c = chars.charAt(last.cycle);
            lastCycled = true;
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
        if (undoCorrection()) {
            lastEnded = null;
            return;
        }
        if (seq.isEmpty()) {
            if (lastEnded != null) delsSinceEnd++;
            if (typedJamo.length() > 0) typedLogValid = false;
            prevWord = null;
            if (wordBuf.length() > 0) wordBuf.setLength(wordBuf.length() - 1);
            else wordBufValid = false;
            sendDownUpKeyEvents(KeyEvent.KEYCODE_DEL);
            lastAction = "del";
            scheduleAfterInput();
            return;
        }
        if (!typedLog.isEmpty()) {
            typedLog.remove(typedLog.size() - 1);
            typedJamo.setLength(Math.max(0, typedJamo.length() - 1));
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
        scheduleAfterInput();
    }

    /** 조합 중인 자모를 글자로 보여 준다. 앞쪽의 다 끝난 글자는 확정한다. */
    private void render() {
        InputConnection ic = getCurrentInputConnection();
        if (ic == null) return;
        lastEditAt = SystemClock.uptimeMillis();
        List<Character> jamos = new ArrayList<>();
        for (Elem e : seq) jamos.add(e.c);
        List<Hangul.Syllable> syl = Hangul.compose(jamos);
        if (syl.size() <= 2 && !seq.isEmpty()) {
            // 대부분의 키: 조합 글자 한 번만 보낸다 (앱과 주고받는 횟수를 줄여 바로 보이게).
            ic.setComposingText(Hangul.text(syl), 1);
            return;
        }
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
                wordBuf.append(done);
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
        wordBuf.append(composingText());
        seq.clear();
        InputConnection ic = getCurrentInputConnection();
        if (ic != null) ic.finishComposingText();
    }

    // ───────────────────────── 추천 단어 ─────────────────────────

    /** 막 끝난 낱말을 배운다 (비밀번호·주소 칸에서는 배우지 않는다). */
    private void learnCurrentWord() {
        if (!suggestOn || fieldNoLearn || words == null) return;
        InputConnection ic = getCurrentInputConnection();
        if (ic == null) return;
        words.learn(Words.lastWord(ic.getTextBeforeCursor(30, 0)));
    }

    /**
     * 띄어쓰기·문장부호 때는 글자를 먼저 넣고 나서 낱말을 배운다 (입력칸 글을 묻느라 키가 늦지 않게).
     * 바로 앞이 글자를 치던 중일 때만 배운다. drop은 그사이 넣은 글자 수다.
     */
    private void learnWordLater(int drop) {
        learnWordLater(drop, null);
    }

    /** sep: 낱말 뒤에 넣을 글자를 알면 넘긴다 (그러면 입력칸 글을 묻지 않아 기다림이 없다). */
    private void learnWordLater(int drop, String sep) {
        if (fieldNoLearn || !isAfterWord()) return;
        learnDrop = drop;
        pendingTouch = touchFor("");
        pendingWord = wordBufValid ? wordBuf.toString() + composingText() : null;
        pendingSep = sep;
        handler.removeCallbacks(learnTask);
        handler.post(learnTask);
    }

    /** 바로 앞이 낱말을 치던 중이었는지. */
    private boolean isAfterWord() {
        String a = lastAction;
        return wordEndFromConfirm || a.startsWith("k:") || a.startsWith("st:") || a.startsWith("cji:") || a.startsWith("e:")
                || "del".equals(a) || (a.startsWith("t:") && a.length() == 3 && Words.isWordChar(a.charAt(2)));
    }

    private final Runnable learnTask = new Runnable() {
        @Override
        public void run() {
            wordEnd(learnDrop);
        }
    };

    /**
     * 낱말이 끝났을 때: 교정 사전 → 오타 교정 순으로 고치고, 고친 낱말을 배운다.
     * drop은 낱말 뒤에 방금 넣은 띄어쓰기·문장부호 글자 수다.
     */
    private void wordEnd(int drop) {
        wordEnd(drop, false);
    }

    /**
     * sync: 엔터처럼 바로 뒤에 보내기가 이어질 때는 기다렸다가 고친다.
     * 아니면 오타 교정(시간이 걸리는 일)은 따로 도는 스레드에서 하고, 끝나면 그때 글이 그대로일 때만 고친다.
     */
    private void wordEnd(int drop, boolean sync) {
        InputConnection ic = getCurrentInputConnection();
        if (ic == null) return;
        String known = pendingWord, knownSep = pendingSep;
        pendingWord = null;
        pendingSep = null;
        String sep, head, word;
        boolean needText = dictTyping && !dictEnds.isEmpty();
        if (known != null && !known.isEmpty() && (knownSep != null || drop == 0) && !needText
                && Words.lastWord(known).equals(known)) {
            // 키보드가 직접 친 낱말: 입력칸 글을 다시 묻지 않는다 (앱을 기다리지 않아 키가 늦어지지 않음).
            sep = drop == 0 ? "" : knownSep;
            head = known;
            word = known;
        } else {
            CharSequence before = ic.getTextBeforeCursor(40 + drop, 0);
            if (before == null || before.length() <= drop) return;
            sep = before.subSequence(before.length() - drop, before.length()).toString();
            if (drop > 0 && Words.isWordChar(sep.charAt(0))) return;
            head = before.subSequence(0, before.length() - drop).toString();
            word = Words.lastWord(head);
        }
        if (word.isEmpty()) return;
        final Words wd = words;
        if (lastEnded != null && wd != null && !secureMode && delsSinceEnd >= 2 && delsSinceEnd <= lastEnded.length() + 1
                && !word.equals(lastEnded)) {
            final String a = lastEnded, b = word;
            work(new Runnable() {
                @Override
                public void run() {
                    wd.addFix(a, b);
                }
            });
        }
        lastEnded = null;
        delsSinceEnd = 0;
        final Speller.Touch touch = pendingTouch;
        pendingTouch = null;
        String fix = null;
        int fixLen = 0;
        int kind = 1;
        // 텍스트 단축어 (예: ㅇㄴㅎ → 안녕하세요.)
        for (String[] sc : shortcuts) {
            String key = sc[0] == null ? "" : sc[0].trim();
            if (!key.isEmpty() && key.equalsIgnoreCase(word)) {
                fix = Store.fill(sc[1]);
                fixLen = word.length();
                kind = 0;
                break;
            }
        }
        // 숫자 8자리 날짜 (예: 20240814 → 2024. 8. 14.)
        if (fix == null && date8) {
            String d = Store.eightDigitDate(word);
            if (d != null) {
                fix = d;
                fixLen = word.length();
                kind = 3;
            }
        }
        if (fix == null && dictTyping) {
            for (int i = 0; i < dictEnds.size(); i++) {
                java.util.regex.Matcher m = dictEnds.get(i).matcher(head);
                if (!m.find()) continue;
                int len = head.length() - m.start();
                boolean boundary = m.start() == 0 || !Words.isWordChar(head.charAt(m.start() - 1));
                if (boundary && len > fixLen) {
                    fix = dictTos.get(i);
                    fixLen = len;
                }
            }
        }
        if (fix != null) {
            String original = head.substring(head.length() - fixLen);
            applyFix(original, fix, sep, kind);
            afterWordEnd(Words.lastWord(fix), sep);
            return;
        }
        if (!autoCorrect || wd == null) {
            afterWordEnd(word, sep);
            return;
        }
        final String prev = prevWord;
        if (sync) {
            String c = wd.correct(word, prev, touch);
            if (c != null) applyFix(word, c, sep, 2);
            else askSystemSpell(word, sep);
            afterWordEnd(c != null ? Words.lastWord(c) : word, sep);
            return;
        }
        final String w0 = word, sep0 = sep;
        final int gen = ++wordEndGen;
        work(new Runnable() {
            @Override
            public void run() {
                final String c = wd.correct(w0, prev, touch);
                handler.post(new Runnable() {
                    @Override
                    public void run() {
                        String result = w0;
                        if (c != null && gen == wordEndGen && stillEndsWith(w0 + sep0)) {
                            applyFix(w0, c, sep0, 2);
                            result = Words.lastWord(c);
                        } else if (c == null && gen == wordEndGen) {
                            askSystemSpell(w0, sep0);
                        }
                        afterWordEnd(result, sep0);
                    }
                });
            }
        });
    }

    private int wordEndGen;
    private int suggestGen;
    /** 바로 앞 낱말 (띄어쓰기로 이어졌을 때만; 문장부호·줄바꿈 뒤에는 없음). */
    private String prevWord;

    private boolean stillEndsWith(String tail) {
        InputConnection ic = getCurrentInputConnection();
        if (ic == null || !seq.isEmpty()) return false;
        CharSequence b = ic.getTextBeforeCursor(tail.length() + 1, 0);
        if (b == null) return false;
        String s = b.toString();
        if (!s.endsWith(tail)) return false;
        // 앞 글자까지 같은 낱말에 붙어 있으면(더 긴 낱말의 끝) 아니다.
        int i = s.length() - tail.length() - 1;
        return i < 0 || !Words.isWordChar(s.charAt(i));
    }

    /** 친 말(original)을 고친 말(fix)로 바꾼다. 바로 뒤 ⌫로 되돌릴 수 있게 기억하고 스페이스바에 잠깐 알린다. */
    private void applyFix(String original, String fix, String sep, int kind) {
        if (fix.equals(original)) return;
        InputConnection ic = getCurrentInputConnection();
        if (ic == null) return;
        lastEditAt = SystemClock.uptimeMillis();
        ic.beginBatchEdit();
        ic.deleteSurroundingText(original.length() + sep.length(), 0);
        ic.commitText(fix + sep, 1);
        ic.endBatchEdit();
        corrOriginal = original;
        corrReplaced = fix;
        corrSep = sep;
        corrActive = true;
        corrKind = kind;
        if ((kind == 1 || kind == 2) && !secureMode) {
            final Words wd = words;
            final String a = original, b = fix;
            if (wd != null) work(new Runnable() {
                @Override
                public void run() {
                    wd.recordCorrection(a, b);
                }
            });
        }
        if (correctionNotice) {
            String o = original.length() > 8 ? original.substring(0, 8) + "…" : original;
            String f = fix.length() > 10 ? fix.substring(0, 10) + "…" : fix;
            showSpaceNote(o + " → " + f + "   ⌫ 되돌리기");
        }
    }

    /** 낱말이 끝난 뒤: 배우기, 앞 낱말과의 짝 배우기, 다음 낱말을 위해 기억. */
    private void afterWordEnd(final String word, String sep) {
        final Words wd = words;
        final String prev = prevWord;
        if (wd != null && suggestOn && !secureMode && !word.isEmpty()) {
            work(new Runnable() {
                @Override
                public void run() {
                    wd.learn(word);
                    wd.learnPair(prev, word);
                }
            });
        }
        lastEnded = word.isEmpty() ? null : word;
        prevWord = " ".equals(sep) && !word.isEmpty() ? word : null;
    }

    /** 낱말장 일(교정·배우기)은 순서대로 한 스레드에서 한다. */
    private final java.util.concurrent.ExecutorService wordWorker = java.util.concurrent.Executors.newSingleThreadExecutor(
            new java.util.concurrent.ThreadFactory() {
                @Override
                public Thread newThread(final Runnable r) {
                    Thread t = new Thread(new Runnable() {
                        @Override
                        public void run() {
                            // 글자 입력·화면 그리기가 늘 먼저 돌도록 낮은 우선순위로
                            Process.setThreadPriority(Process.THREAD_PRIORITY_BACKGROUND);
                            r.run();
                        }
                    }, "word-worker");
                    return t;
                }
            });

    private void work(Runnable r) {
        try {
            wordWorker.execute(r);
        } catch (RuntimeException ignored) {
        }
    }

    // ───────── 고침 알림: 스페이스바에 잠깐 ─────────

    private boolean correctionNotice = true;
    private boolean spaceNoteOn;

    private final Runnable clearSpaceNote = new Runnable() {
        @Override
        public void run() {
            if (spaceNoteOn && spaceKey != null && keysArea != null) {
                spaceKey.label = spaceText;
                keysArea.invalidate();
            }
            spaceNoteOn = false;
        }
    };

    private void showSpaceNote(String text) {
        if (spaceKey == null || keysArea == null) return;
        spaceKey.label = text;
        spaceNoteOn = true;
        keysArea.invalidate();
        handler.removeCallbacks(clearSpaceNote);
        handler.postDelayed(clearSpaceNote, 2500);
    }

    // ───────── 손가락 위치 기록 (쿼티 한글) ─────────

    /** 지금 치는 낱말의 자모마다: 키 가장자리에 얼마나 가까웠는지와 가장 가까운 다른 키의 자모. */
    private final List<float[]> typedLog = new ArrayList<>();
    private boolean typedLogValid = true;

    private Speller.Touch pendingTouch;
    private final StringBuilder typedJamo = new StringBuilder();

    /** 지금까지 기록한 손가락 위치를 꺼내고 기록을 비운다. */
    private Speller.Touch touchFor(String unused) {
        if (!typedLogValid || typedLog.isEmpty()) {
            resetTyped();
            return null;
        }
        float[] edge = new float[typedLog.size()];
        char[] alt = new char[typedLog.size()];
        for (int i = 0; i < typedLog.size(); i++) {
            edge[i] = typedLog.get(i)[0];
            alt[i] = (char) typedLog.get(i)[1];
        }
        resetTyped();
        return new Speller.Touch(edge, alt);
    }

    private void resetTyped() {
        typedLog.clear();
        typedJamo.setLength(0);
        typedLogValid = true;
        wordBuf.setLength(0);
        wordBufValid = true;
    }

    /** 지금 치는 낱말 (키보드가 직접 넣은 글자로 모음): 낱말 끝에서 입력칸을 다시 묻지 않으려고. */
    private final StringBuilder wordBuf = new StringBuilder();
    private boolean wordBufValid;
    private String pendingWord, pendingSep;

    private String composingText() {
        if (seq.isEmpty()) return "";
        List<Character> jamos = new ArrayList<>();
        for (Elem e : seq) jamos.add(e.c);
        return Hangul.text(Hangul.compose(jamos));
    }

    /** 글자 키를 눌렀을 때 손가락 위치를 기록한다. */
    private void logTouch(String action) {
        if (keysArea == null) return;
        char c = action.charAt(action.length() - 1);
        if (action.startsWith("e:")) c = Character.toLowerCase(c);
        KeyboardView.Key alt = keysArea.touchAlt;
        char a = 0;
        if (alt != null && alt.action != null && (alt.action.startsWith("k:") || alt.action.startsWith("e:"))) {
            a = alt.action.charAt(alt.action.length() - 1);
            if (alt.action.startsWith("e:")) a = Character.toLowerCase(a);
        }
        typedLog.add(new float[]{keysArea.touchEdge, a});
        typedJamo.append(c);
    }

    // ───────── 휴대폰 맞춤법 검사기 (있으면) ─────────

    private android.view.textservice.SpellCheckerSession spellSession;
    private boolean systemSpell = true;
    private String spellWord, spellSep;

    private void askSystemSpell(String word, String sep) {
        if (!systemSpell || words == null || !words.looksWrong(word)) return;
        try {
            if (spellSession == null) {
                android.view.textservice.TextServicesManager tsm = (android.view.textservice.TextServicesManager)
                        getSystemService(Context.TEXT_SERVICES_MANAGER_SERVICE);
                if (tsm == null) return;
                spellSession = tsm.newSpellCheckerSession(null, java.util.Locale.KOREAN, spellListener, false);
                if (spellSession == null) {
                    systemSpell = false;
                    return;
                }
            }
            spellWord = word;
            spellSep = sep;
            spellSession.getSentenceSuggestions(new android.view.textservice.TextInfo[]{
                    new android.view.textservice.TextInfo(word)}, 3);
        } catch (RuntimeException e) {
            systemSpell = false;
        }
    }

    private final android.view.textservice.SpellCheckerSession.SpellCheckerSessionListener spellListener =
            new android.view.textservice.SpellCheckerSession.SpellCheckerSessionListener() {
                @Override
                public void onGetSuggestions(android.view.textservice.SuggestionsInfo[] results) {
                }

                @Override
                public void onGetSentenceSuggestions(android.view.textservice.SentenceSuggestionsInfo[] results) {
                    final String w = spellWord, sep = spellSep;
                    if (results == null || results.length == 0 || results[0] == null || w == null) return;
                    android.view.textservice.SentenceSuggestionsInfo r = results[0];
                    if (r.getSuggestionsCount() == 0) return;
                    android.view.textservice.SuggestionsInfo si = r.getSuggestionsInfoAt(0);
                    if (si == null || si.getSuggestionsCount() <= 0) return;
                    int attrs = si.getSuggestionsAttributes();
                    if ((attrs & android.view.textservice.SuggestionsInfo.RESULT_ATTR_LOOKS_LIKE_TYPO) == 0) return;
                    final String fix = si.getSuggestionAt(0);
                    if (fix == null || fix.isEmpty() || fix.equals(w) || fix.contains(" ") && fix.length() > w.length() + 4) return;
                    handler.post(new Runnable() {
                        @Override
                        public void run() {
                            if (stillEndsWith(w + sep)) applyFix(w, fix, sep, 2);
                        }
                    });
                }
            };

    /** 고친 바로 뒤에 ⌫를 누르면 원래 친 대로 되돌리고, 그 낱말은 다시 고치지 않는다. */
    private boolean undoCorrection() {
        if (!corrActive || !seq.isEmpty()) return false;
        corrActive = false;
        InputConnection ic = getCurrentInputConnection();
        if (ic == null) return false;
        String tail = corrReplaced + corrSep;
        CharSequence before = ic.getTextBeforeCursor(tail.length(), 0);
        if (before == null || !tail.equals(before.toString())) return false;
        lastEditAt = SystemClock.uptimeMillis();
        ic.beginBatchEdit();
        ic.deleteSurroundingText(tail.length(), 0);
        ic.commitText(corrOriginal + corrSep, 1);
        ic.endBatchEdit();
        if (words != null && corrKind == 2) {
            final Words wd = words;
            final String keep = Words.lastWord(corrOriginal);
            work(new Runnable() {
                @Override
                public void run() {
                    wd.accept(keep);
                }
            });
        }
        lastAction = "undo";
        return true;
    }

    private void updateSuggestions() {
        List<String> next = new ArrayList<>();
        if (stripHidden) {
            suggestions = next;
            return;
        }
        InputConnection ic = getCurrentInputConnection();
        if (suggestOn && !fieldNoLearn && !wantListening && page == PAGE_LETTERS && ic != null && words != null) {
            CharSequence b = ic.getTextBeforeCursor(30, 0);
            final String prefix = Words.lastWord(b);
            final String prev = prevWord != null && prefix.isEmpty() && b != null && b.length() > 0
                    && b.charAt(b.length() - 1) == ' ' ? prevWord : null;
            final Words wd = words;
            final int gen = ++suggestGen;
            // 추천 계산은 따로 도는 스레드에서 (교정 중이어도 키보드가 기다리지 않게)
            work(new Runnable() {
                @Override
                public void run() {
                    final List<String> list = !prefix.isEmpty() ? wd.suggest(prefix, 3)
                            : prev != null ? wd.next(prev, 3) : new ArrayList<String>();
                    handler.post(new Runnable() {
                        @Override
                        public void run() {
                            if (gen != suggestGen || list.equals(suggestions)) return;
                            suggestions = list;
                            if (!statusShowing && !toolsShowing && !fixShowing) showMiddle();
                        }
                    });
                }
            });
            return;
        }
        if (next.equals(suggestions)) return;
        suggestions = next;
        if (!statusShowing && !toolsShowing) showMiddle();
    }

    /** 추천 단어를 고르면 치던 낱말을 그 단어로 바꾸고 한 칸 띄운다. */
    private void applySuggestion(String word) {
        InputConnection ic = getCurrentInputConnection();
        if (ic == null) return;
        // 추천 단어는 손이 멈췄을 때만 새로 고치므로, 그 뒤에 더 친 글자와 맞지 않는 추천은 넣지 않고 새로 고친다.
        CharSequence nowText = ic.getTextBeforeCursor(30, 0);
        String now = Words.lastWord(nowText);
        if (now.isEmpty() && seq.isEmpty() && nowText != null && nowText.length() > 0
                && nowText.charAt(nowText.length() - 1) == ' ') {
            // 다음 낱말 추천: 그대로 넣고 한 칸 띄운다.
            beforeKey();
            lastEditAt = SystemClock.uptimeMillis();
            ic.commitText(word + " ", 1);
            resetTyped();
            afterWordEnd(word, " ");
            lastAction = "suggest";
            lastSpaceAt = SystemClock.uptimeMillis();
            suggestions = new ArrayList<>();
            showMiddle();
            scheduleAfterInput();
            return;
        }
        if (now.isEmpty() || !Words.jamo(word.toLowerCase()).startsWith(Words.jamo(now.toLowerCase()))) {
            updateSuggestions();
            return;
        }
        beforeKey();
        lastEditAt = SystemClock.uptimeMillis();
        ic.beginBatchEdit();
        try {
            if (!seq.isEmpty()) {
                seq.clear();
                ic.setComposingText("", 1);
                ic.finishComposingText();
            }
            String typed = Words.lastWord(ic.getTextBeforeCursor(30, 0));
            if (!typed.isEmpty()) ic.deleteSurroundingText(typed.length(), 0);
            ic.commitText(word + " ", 1);
            resetTyped();
        } finally {
            ic.endBatchEdit();
        }
        afterWordEnd(word, " ");
        lastAction = "suggest";
        lastSpaceAt = SystemClock.uptimeMillis();
        suggestions = new ArrayList<>();
        showMiddle();
        scheduleAfterInput();
    }

    // ───────────────────────── 텍스트 편집 ─────────────────────────

    private void editAction(String action) {
        InputConnection ic = getCurrentInputConnection();
        if (ic == null) return;
        commitAll();
        wordBufValid = false;
        prevWord = null;
        int meta = selectMode ? KeyEvent.META_SHIFT_ON | KeyEvent.META_SHIFT_LEFT_ON : 0;
        int ctrl = KeyEvent.META_CTRL_ON | KeyEvent.META_CTRL_LEFT_ON;
        switch (action) {
            case "nav:left": sendKey(ic, KeyEvent.KEYCODE_DPAD_LEFT, meta); break;
            case "nav:right": sendKey(ic, KeyEvent.KEYCODE_DPAD_RIGHT, meta); break;
            case "nav:up": sendKey(ic, KeyEvent.KEYCODE_DPAD_UP, meta); break;
            case "nav:down": sendKey(ic, KeyEvent.KEYCODE_DPAD_DOWN, meta); break;
            case "nav:home": sendKey(ic, KeyEvent.KEYCODE_MOVE_HOME, meta); break;
            case "nav:end": sendKey(ic, KeyEvent.KEYCODE_MOVE_END, meta); break;
            case "nav:wordl": sendKey(ic, KeyEvent.KEYCODE_DPAD_LEFT, meta | ctrl); break;
            case "nav:wordr": sendKey(ic, KeyEvent.KEYCODE_DPAD_RIGHT, meta | ctrl); break;
            case "ed:all": ic.performContextMenuAction(android.R.id.selectAll); break;
            case "ed:copy": ic.performContextMenuAction(android.R.id.copy); break;
            case "ed:cut": ic.performContextMenuAction(android.R.id.cut); break;
            case "ed:paste": ic.performContextMenuAction(android.R.id.paste); break;
            case "ed:select":
                selectMode = !selectMode;
                buildKeys();
                break;
            default:
                break;
        }
    }

    private void sendKey(InputConnection ic, int code, int meta) {
        long t = SystemClock.uptimeMillis();
        ic.sendKeyEvent(new KeyEvent(t, t, KeyEvent.ACTION_DOWN, code, 0, meta));
        ic.sendKeyEvent(new KeyEvent(t, t, KeyEvent.ACTION_UP, code, 0, meta));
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

    // ───────── AI 교정 (설정에서 켰을 때만, ☰ → ✨ AI 교정) ─────────

    private boolean aiBusy;

    /**
     * AI로 글을 바꾼다 (교정·다듬기·메일체·번역). target이 null이면 고른 글, 없으면 커서 앞의 글(최대 1,500자).
     * target을 주면 그 글(방금 말한 글)만. 주민번호·전화번호는 가려서 보낸다. 바로 뒤 ⌫로 되돌린다.
     */
    private void aiRun(final int mode, String target, final boolean loud) {
        if (aiBusy) return;
        final String key = Store.getAiKey(this);
        if (key.isEmpty()) return;
        InputConnection ic = getCurrentInputConnection();
        if (ic == null) return;
        if (target == null) {
            commitAll();
            CharSequence sel = ic.getSelectedText(0);
            if (sel != null && sel.length() > 0) {
                aiSelected(mode, key, sel.toString());
                return;
            }
            CharSequence b = ic.getTextBeforeCursor(1500, 0);
            target = b == null ? "" : b.toString();
        }
        final String original = target;
        if (original.trim().isEmpty()) {
            if (loud) {
                setStatus("바꿀 글이 없습니다");
                handler.postDelayed(clearStatus, 2000);
            }
            return;
        }
        aiBusy = true;
        setStatus(AiClient.busyText(mode));
        final String model = Store.aiModelId(this);
        new Thread(new Runnable() {
            @Override
            public void run() {
                String fixed = null, error = null;
                try {
                    fixed = AiClient.transform(key, model, original, mode);
                } catch (Exception e) {
                    error = e.getMessage();
                }
                final String f = fixed, err = error;
                handler.post(new Runnable() {
                    @Override
                    public void run() {
                        aiBusy = false;
                        applyAi(original, f, err);
                    }
                });
            }
        }, "ai-run").start();
    }

    /** 고른 글만 바꾼다: 결과가 오면 고른 자리가 그대로일 때 바꿔 넣는다. */
    private void aiSelected(final int mode, final String key, final String original) {
        aiBusy = true;
        setStatus(AiClient.busyText(mode));
        final String model = Store.aiModelId(this);
        new Thread(new Runnable() {
            @Override
            public void run() {
                String fixed = null, error = null;
                try {
                    fixed = AiClient.transform(key, model, original, mode);
                } catch (Exception e) {
                    error = e.getMessage();
                }
                final String f = fixed, err = error;
                handler.post(new Runnable() {
                    @Override
                    public void run() {
                        aiBusy = false;
                        InputConnection ic = getCurrentInputConnection();
                        CharSequence sel = ic == null ? null : ic.getSelectedText(0);
                        if (f == null) {
                            setStatus("AI 실패: " + (err == null ? "알 수 없는 오류" : err));
                        } else if (sel == null || !sel.toString().equals(original)) {
                            setStatus("그사이 고른 글이 바뀌어 적용하지 않았습니다");
                        } else {
                            ic.commitText(f, 1);
                            setStatus("✨ 바꿨습니다");
                        }
                        handler.postDelayed(clearStatus, 3500);
                    }
                });
            }
        }, "ai-sel").start();
    }

    /** 커서 앞의 글을 AI에 보내 오타·맞춤법만 고친 글로 바꾼다. 바로 뒤 ⌫로 되돌린다. */
    private void aiCorrect() {
        if (aiBusy) return;
        final String key = Store.getAiKey(this);
        if (key.isEmpty()) {
            setStatus("설정 > AI 교정에서 API 키를 먼저 넣어 주세요");
            handler.postDelayed(clearStatus, 3000);
            return;
        }
        commitAll();
        InputConnection ic = getCurrentInputConnection();
        if (ic == null) return;
        CharSequence b = ic.getTextBeforeCursor(1500, 0);
        final String original = b == null ? "" : b.toString();
        if (original.trim().isEmpty()) {
            setStatus("고칠 글이 없습니다");
            handler.postDelayed(clearStatus, 2000);
            return;
        }
        aiBusy = true;
        setStatus("✨ AI가 고치는 중…");
        final String model = Store.aiModelId(this);
        new Thread(new Runnable() {
            @Override
            public void run() {
                String fixed = null, error = null;
                try {
                    fixed = AiClient.correct(key, model, original);
                } catch (Exception e) {
                    error = e.getMessage();
                }
                final String f = fixed, err = error;
                handler.post(new Runnable() {
                    @Override
                    public void run() {
                        aiBusy = false;
                        applyAi(original, f, err);
                    }
                });
            }
        }, "ai-correct").start();
    }

    private void applyAi(String original, String fixed, String error) {
        if (fixed == null) {
            setStatus("AI 실패: " + (error == null ? "알 수 없는 오류" : error));
            handler.postDelayed(clearStatus, 4000);
            return;
        }
        InputConnection ic = getCurrentInputConnection();
        CharSequence b = ic == null ? null : ic.getTextBeforeCursor(original.length() + 1, 0);
        if (b == null || !b.toString().endsWith(original)) {
            setStatus("그사이 글이 바뀌어 적용하지 않았습니다");
            handler.postDelayed(clearStatus, 3000);
            return;
        }
        if (fixed.equals(original)) {
            setStatus("✨ 고칠 곳이 없습니다");
            handler.postDelayed(clearStatus, 2500);
            return;
        }
        lastEditAt = SystemClock.uptimeMillis();
        ic.beginBatchEdit();
        ic.deleteSurroundingText(original.length(), 0);
        ic.commitText(fixed, 1);
        ic.endBatchEdit();
        corrOriginal = original;
        corrReplaced = fixed;
        corrSep = "";
        corrActive = true;
        corrKind = 4;
        wordBufValid = false;
        if (original.equals(lastVoiceOut)) lastVoiceOut = fixed;
        setStatus("✨ AI가 바꿨습니다 · 바로 ⌫를 누르면 되돌립니다");
        handler.postDelayed(clearStatus, 3500);
    }

    // ───────── 낱말을 누르면 바른 말 추천 ─────────

    private boolean fixShowing;
    private String fixWord = "";
    private int fixLeft, fixRight;
    private List<String> fixList = new ArrayList<>();
    private int tapGen;

    /** 글 속 낱말을 눌러 커서가 그 안(또는 끝)에 오면, 그 낱말이 틀린 꼴일 때 위 줄에 바른 말을 보여 준다. */
    private final Runnable tapCheck = new Runnable() {
        @Override
        public void run() {
            InputConnection ic = getCurrentInputConnection();
            final Words wd = words;
            if (ic == null || wd == null || !seq.isEmpty()) return;
            CharSequence b = ic.getTextBeforeCursor(30, 0);
            CharSequence a = ic.getTextAfterCursor(30, 0);
            String left = Words.lastWord(b);
            int r = 0;
            while (a != null && r < a.length() && Words.isWordChar(a.charAt(r))) r++;
            final String right = a == null ? "" : a.subSequence(0, r).toString();
            final String word = left + right;
            if (word.length() < 2 || (right.isEmpty() && b != null && b.length() > 0
                    && !Words.isWordChar(b.charAt(b.length() - 1)))) {
                if (fixShowing) {
                    fixShowing = false;
                    showMiddle();
                }
                return;
            }
            final int lLen = left.length(), rLen = right.length();
            final int gen = ++tapGen;
            work(new Runnable() {
                @Override
                public void run() {
                    final List<String> list = wd.suggestFor(word, null);
                    handler.post(new Runnable() {
                        @Override
                        public void run() {
                            if (gen != tapGen) return;
                            fixWord = word;
                            fixLeft = lLen;
                            fixRight = rLen;
                            if (list.isEmpty()) {
                                fixList = new ArrayList<>();
                                if (fixShowing) {
                                    fixShowing = false;
                                    showMiddle();
                                }
                                return;
                            }
                            fixWord = word;
                            fixLeft = lLen;
                            fixRight = rLen;
                            fixList = list;
                            fixShowing = true;
                            toolsShowing = false;
                            showMiddle();
                        }
                    });
                    askKiwiForTap(word, gen);
                }
            });
        }
    };

    /** 누른 낱말을 Kiwi에도 물어, 다른 후보가 있으면 덧붙인다. */
    private void askKiwiForTap(final String word, final int gen) {
        handler.post(new Runnable() {
            @Override
            public void run() {
                KiwiService.Client k = kiwiClient();
                if (k == null) return;
                k.check(word, 8000, new KiwiService.Client.Result() {
                    @Override
                    public void done(List<KiwiFix.Edit> edits, String error) {
                        if (gen != tapGen || !word.equals(fixWord)) return;
                        for (KiwiFix.Edit e : edits) {
                            if (!kiwiAccept(e) || e.start != 0 || e.end != word.length()) continue;
                            if (fixList.contains(e.fixed)) continue;
                            List<String> l = new ArrayList<>(fixList);
                            l.add(e.fixed);
                            fixList = l;
                            fixShowing = true;
                            toolsShowing = false;
                            showMiddle();
                        }
                    }
                });
            }
        });
    }

    private void showFixChips() {
        TextView label = chip(fixWord + " →", null);
        label.setTextColor(ui.getColor(R.color.kb_text_sub));
        label.setBackgroundResource(0);
        middleRow.addView(label);
        for (final String s : fixList) {
            middleRow.addView(chip("✓ " + s, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    buzz();
                    applyTapFix(s);
                }
            }));
        }
        middleRow.addView(chip("✕", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                fixShowing = false;
                showMiddle();
            }
        }));
    }

    private void applyTapFix(String s) {
        InputConnection ic = getCurrentInputConnection();
        fixShowing = false;
        if (ic == null) {
            showMiddle();
            return;
        }
        CharSequence b = ic.getTextBeforeCursor(fixLeft, 0);
        CharSequence a = ic.getTextAfterCursor(fixRight, 0);
        String now = (b == null ? "" : b.toString()) + (a == null ? "" : a.toString());
        if (now.equals(fixWord)) {
            lastEditAt = SystemClock.uptimeMillis();
            ic.beginBatchEdit();
            ic.deleteSurroundingText(fixLeft, fixRight);
            ic.commitText(s, 1);
            ic.endBatchEdit();
            corrOriginal = fixWord;
            corrReplaced = s;
            corrSep = "";
            corrActive = fixRight == 0;
            corrKind = 5;
            wordBufValid = false;
            final Words wd = words;
            final String typo = fixWord;
            if (wd != null) work(new Runnable() {
                @Override
                public void run() {
                    wd.addFix(typo, s);
                    wd.recordCorrection(typo, s);
                }
            });
        }
        showMiddle();
    }

    // ───────── ✓ 맞춤법 검사: 인터넷 없이 커서 앞 글 전체를 고친다 ─────────

    /**
     * 커서 앞 글 전체를 검사한다. review면 고칠 곳을 하나씩 보여 주고 고르게 한다.
     * 우리 규칙으로 찾은 곳 + (켰으면) Kiwi가 찾은 곳을 합친다.
     */
    private void checkAll(final boolean review) {
        commitAll();
        InputConnection ic = getCurrentInputConnection();
        final Words wd = words;
        if (ic == null || wd == null) return;
        CharSequence b = ic.getTextBeforeCursor(1500, 0);
        final String original = b == null ? "" : b.toString();
        if (original.trim().isEmpty()) {
            setStatus("고칠 글이 없습니다");
            handler.postDelayed(clearStatus, 2000);
            return;
        }
        setStatus("✓ 맞춤법을 보는 중…");
        work(new Runnable() {
            @Override
            public void run() {
                final List<KiwiFix.Edit> edits = new ArrayList<>();
                String prev = null;
                int i = 0, n = original.length();
                while (i < n) {
                    char c = original.charAt(i);
                    if (!Words.isWordChar(c)) {
                        if (c != ' ') prev = null;
                        i++;
                        continue;
                    }
                    int j = i;
                    while (j < n && Words.isWordChar(original.charAt(j))) j++;
                    String w = original.substring(i, j);
                    String fix = wd.correct(w, prev, null);
                    if (fix != null && !fix.equals(w)) {
                        edits.add(new KiwiFix.Edit(i, j, w, fix, 0));
                        prev = Words.lastWord(fix);
                    } else {
                        prev = w;
                    }
                    i = j;
                }
                handler.post(new Runnable() {
                    @Override
                    public void run() {
                        withKiwi(original, edits, review);
                    }
                });
            }
        });
    }

    /** Kiwi를 켰으면 원문을 한 번 더 보게 하고, 우리 결과와 겹치지 않는 고침만 더한다. */
    private void withKiwi(final String original, final List<KiwiFix.Edit> own, final boolean review) {
        KiwiService.Client k = kiwiClient();
        if (k == null) {
            startApply(original, own, review);
            return;
        }
        setStatus("✓ Kiwi로 한 번 더 보는 중…");
        k.check(original, 25000, new KiwiService.Client.Result() {
            @Override
            public void done(List<KiwiFix.Edit> edits, String error) {
                List<KiwiFix.Edit> all = new ArrayList<>(own);
                for (KiwiFix.Edit e : edits) {
                    if (!kiwiAccept(e)) continue;
                    boolean overlap = false;
                    for (KiwiFix.Edit o : own) {
                        if (e.start < o.end && o.start < e.end) {
                            overlap = true;
                            break;
                        }
                    }
                    if (!overlap) all.add(e);
                }
                Collections.sort(all, new Comparator<KiwiFix.Edit>() {
                    @Override
                    public int compare(KiwiFix.Edit a, KiwiFix.Edit b) {
                        return a.start - b.start;
                    }
                });
                startApply(original, all, review);
            }
        });
    }

    /** Kiwi가 고친 것 중 믿을 만한 것만: 오타 비용 1.5 이하이고, 우리 사전으로 봐도 고친 말이 더 자연스러울 때. */
    private boolean kiwiAccept(KiwiFix.Edit e) {
        if (e.cost > 1.5f || e.fixed.isEmpty()) return false;
        Words wd = words;
        if (wd == null) return true;
        return wd.natural(e.fixed) - wd.natural(e.original) >= 0.5f;
    }

    private KiwiService.Client kiwi;

    /** 고급 교정(Kiwi)을 켜고 모델을 내려받았을 때만. */
    private KiwiService.Client kiwiClient() {
        if (!Store.flagOn(this, "kiwi_on", false) || !KiwiService.modelReady(this)) return null;
        if (kiwi == null) kiwi = new KiwiService.Client(this);
        return kiwi;
    }

    private static String applyEdits(String text, List<KiwiFix.Edit> edits) {
        StringBuilder sb = new StringBuilder(text);
        for (int i = edits.size() - 1; i >= 0; i--) {
            KiwiFix.Edit e = edits.get(i);
            if (e.end <= sb.length() && sb.substring(e.start, e.end).equals(e.original)) sb.replace(e.start, e.end, e.fixed);
        }
        return sb.toString();
    }

    private void startApply(String original, List<KiwiFix.Edit> edits, boolean review) {
        if (edits.isEmpty()) {
            setStatus("✓ 고칠 곳을 찾지 못했습니다");
            handler.postDelayed(clearStatus, 2500);
            return;
        }
        if (!review) {
            finishCheck(original, applyEdits(original, edits), edits.size());
            return;
        }
        reviewOriginal = original;
        reviewText = original;
        reviewEdits = edits;
        reviewIndex = 0;
        reviewDelta = 0;
        reviewDone = 0;
        reviewShowing = true;
        statusShowing = false;
        showMiddle();
    }

    // ───────── 하나씩 검사: 고칠 곳마다 바꿀지 고른다 ─────────

    private boolean reviewShowing;
    private String reviewOriginal = "", reviewText = "";
    private List<KiwiFix.Edit> reviewEdits = new ArrayList<>();
    private int reviewIndex, reviewDelta, reviewDone;

    private void showReviewChips() {
        if (reviewIndex >= reviewEdits.size()) {
            endReview();
            return;
        }
        final KiwiFix.Edit e = reviewEdits.get(reviewIndex);
        TextView label = chip((reviewIndex + 1) + "/" + reviewEdits.size() + "  " + e.original + " →", null);
        label.setTextColor(ui.getColor(R.color.kb_text_sub));
        label.setBackgroundResource(0);
        middleRow.addView(label);
        middleRow.addView(chip("✓ " + e.fixed, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                buzz();
                reviewApply(e);
            }
        }));
        middleRow.addView(chip("건너뛰기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                buzz();
                reviewIndex++;
                showMiddle();
            }
        }));
        middleRow.addView(chip("나머지 모두", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                buzz();
                while (reviewIndex < reviewEdits.size() && reviewShowing) reviewApply(reviewEdits.get(reviewIndex));
            }
        }));
        middleRow.addView(chip("✕", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                endReview();
            }
        }));
    }

    private void reviewApply(KiwiFix.Edit e) {
        InputConnection ic = getCurrentInputConnection();
        CharSequence now = ic == null ? null : ic.getTextBeforeCursor(reviewText.length() + 1, 0);
        if (now == null || !now.toString().endsWith(reviewText)) {
            reviewShowing = false;
            setStatus("그사이 글이 바뀌어 검사를 멈췄습니다");
            handler.postDelayed(clearStatus, 3000);
            return;
        }
        int s0 = e.start + reviewDelta, e0 = e.end + reviewDelta;
        if (e0 > reviewText.length() || !reviewText.substring(s0, e0).equals(e.original)) {
            reviewIndex++;
            showMiddle();
            return;
        }
        String next = reviewText.substring(0, s0) + e.fixed + reviewText.substring(e0);
        lastEditAt = SystemClock.uptimeMillis();
        ic.beginBatchEdit();
        ic.deleteSurroundingText(reviewText.length() - s0, 0);
        ic.commitText(next.substring(s0), 1);
        ic.endBatchEdit();
        reviewDelta += e.fixed.length() - e.original.length();
        reviewText = next;
        reviewIndex++;
        reviewDone++;
        wordBufValid = false;
        showMiddle();
    }

    private void endReview() {
        boolean wasShowing = reviewShowing;
        reviewShowing = false;
        if (wasShowing && reviewDone > 0) {
            corrOriginal = reviewOriginal;
            corrReplaced = reviewText;
            corrSep = "";
            corrActive = true;
            corrKind = 4;
            setStatus("✓ " + reviewDone + "곳 고쳤습니다 · 바로 ⌫를 누르면 모두 되돌립니다");
            handler.postDelayed(clearStatus, 3500);
        } else {
            showMiddle();
        }
    }

    private void finishCheck(String original, String fixed, int count) {
        if (count == 0 || fixed.equals(original)) {
            setStatus("✓ 고칠 곳을 찾지 못했습니다");
            handler.postDelayed(clearStatus, 2500);
            return;
        }
        InputConnection ic2 = getCurrentInputConnection();
        CharSequence now = ic2 == null ? null : ic2.getTextBeforeCursor(original.length() + 1, 0);
        if (now == null || !now.toString().endsWith(original)) {
            setStatus("그사이 글이 바뀌어 적용하지 않았습니다");
            handler.postDelayed(clearStatus, 3000);
            return;
        }
        lastEditAt = SystemClock.uptimeMillis();
        ic2.beginBatchEdit();
        ic2.deleteSurroundingText(original.length(), 0);
        ic2.commitText(fixed, 1);
        ic2.endBatchEdit();
        corrOriginal = original;
        corrReplaced = fixed;
        corrSep = "";
        corrActive = true;
        corrKind = 4;
        wordBufValid = false;
        setStatus("✓ " + count + "곳 고쳤습니다 · 바로 ⌫를 누르면 되돌립니다");
        handler.postDelayed(clearStatus, 3500);
    }

    // ───────── 보안 모드: 배우기·클립보드 기록·문구 사용 기록을 멈춘다 (환자 정보 등을 쓸 때) ─────────

    private boolean secureMode;

    private void setSecure(boolean on) {
        secureMode = on;
        Store.setFlagOn(this, "secure", on);
        spaceText = spaceLabel();
        if (spaceKey != null && keysArea != null) {
            spaceKey.label = spaceText;
            keysArea.invalidate();
        }
        setStatus(on ? "🔒 보안 모드: 이 휴대폰에 낱말·클립보드를 남기지 않습니다" : "🔓 보안 모드를 껐습니다");
        handler.postDelayed(clearStatus, 3000);
        showMiddle();
    }

    private boolean voiceCommands = true;
    /** 말로 마지막에 넣은 글 (방금 거 지워 용). */
    private String lastVoiceOut = "";

    private static final java.util.regex.Pattern CMD_UNDO = java.util.regex.Pattern.compile(
            "^(방금|마지막|조금 전)\\s*(말|거|것|문장|내용)?\\s*(지워|지우기|삭제|취소|없애)\\s*(줘|주세요|해 ?줘|해)?[.!]?$");
    private static final java.util.regex.Pattern CMD_WORD = java.util.regex.Pattern.compile(
            "^(한\\s*)?(단어|낱말)\\s*(지워|삭제)\\s*(줘|주세요)?[.!]?$");
    private static final java.util.regex.Pattern CMD_REPLACE = java.util.regex.Pattern.compile(
            "^(.{1,20}?)\\s*(을|를)\\s*(.{1,30}?)\\s*(으로|로)\\s*(바꿔|고쳐|수정해|변경해)\\s*(줘|주세요)?[.!]?$");

    private static final java.util.regex.Pattern CMD_CLEAR = java.util.regex.Pattern.compile(
            "^(모두|전부|다)\\s*(지워|지우기|삭제)\\s*(줘|주세요|해 ?줘)?[.!]?$");
    private static final java.util.regex.Pattern CMD_RESTORE = java.util.regex.Pattern.compile(
            "^(되돌려|되살려|실행\\s*취소|다시\\s*살려)\\s*(줘|주세요)?[.!]?$");
    private static final java.util.regex.Pattern CMD_SEND = java.util.regex.Pattern.compile(
            "^(보내기|전송|보내\\s*줘|보내\\s*주세요|전송해\\s*줘|전송\\s*해)[.!]?$");
    private static final java.util.regex.Pattern CMD_STOP = java.util.regex.Pattern.compile(
            "^(그만|중지|마이크\\s*(꺼|끄기|꺼\\s*줘)|듣기\\s*(그만|중지|끝)|받아쓰기\\s*(그만|끝))\\s*(해\\s*줘)?[.!]?$");
    private String lastRemoved;           // '되돌려'로 되살릴 글

    private boolean isVoiceCommand(String raw) {
        if (!voiceCommands || raw == null) return false;
        String t = raw.trim();
        return CMD_UNDO.matcher(t).matches() || CMD_WORD.matcher(t).matches() || CMD_REPLACE.matcher(t).matches()
                || CMD_CLEAR.matcher(t).matches() || CMD_RESTORE.matcher(t).matches() || CMD_SEND.matcher(t).matches()
                || CMD_STOP.matcher(t).matches();
    }

    /** 말로 한 고치기 명령을 처리한다. 명령이었으면 true. */
    private boolean voiceCommand(String raw, InputConnection ic) {
        if (!voiceCommands || raw == null) return false;
        String t = raw.trim();
        java.util.regex.Matcher m;
        if (CMD_UNDO.matcher(t).matches()) {
            CharSequence b = ic.getTextBeforeCursor(Math.max(1, lastVoiceOut.length()), 0);
            if (!lastVoiceOut.isEmpty() && b != null && b.toString().equals(lastVoiceOut)) {
                ic.deleteSurroundingText(lastVoiceOut.length(), 0);
                lastRemoved = lastVoiceOut;
                lastVoiceOut = "";
                setStatus("방금 말한 것을 지웠습니다");
            } else {
                setStatus("지울 말을 찾지 못했습니다");
            }
            return true;
        }
        if (CMD_WORD.matcher(t).matches()) {
            deleteWords(1);
            setStatus("낱말 하나를 지웠습니다");
            return true;
        }
        if (CMD_CLEAR.matcher(t).matches()) {
            CharSequence before = ic.getTextBeforeCursor(20000, 0);
            CharSequence after = ic.getTextAfterCursor(20000, 0);
            int nb = before == null ? 0 : before.length(), na = after == null ? 0 : after.length();
            if (nb + na == 0) {
                setStatus("지울 글이 없습니다");
                return true;
            }
            lastRemoved = (before == null ? "" : before.toString()) + (after == null ? "" : after.toString());
            ic.beginBatchEdit();
            ic.deleteSurroundingText(nb, na);
            ic.endBatchEdit();
            lastVoiceOut = "";
            setStatus("모두 지웠습니다 · '되돌려'라고 말하면 돌아옵니다");
            return true;
        }
        if (CMD_RESTORE.matcher(t).matches()) {
            if (lastRemoved == null || lastRemoved.isEmpty()) {
                setStatus("되돌릴 글이 없습니다");
            } else {
                ic.commitText(lastRemoved, 1);
                lastRemoved = null;
                setStatus("되돌렸습니다");
            }
            return true;
        }
        if (CMD_SEND.matcher(t).matches()) {
            EditorInfo ei = getCurrentInputEditorInfo();
            int action = ei == null ? 0 : ei.imeOptions & EditorInfo.IME_MASK_ACTION;
            boolean noAction = ei != null && (ei.imeOptions & EditorInfo.IME_FLAG_NO_ENTER_ACTION) != 0;
            if (!noAction && (action == EditorInfo.IME_ACTION_SEND || action == EditorInfo.IME_ACTION_GO
                    || action == EditorInfo.IME_ACTION_SEARCH || action == EditorInfo.IME_ACTION_DONE)) {
                ic.performEditorAction(action);
            } else {
                sendDownUpKeyEvents(KeyEvent.KEYCODE_ENTER);
            }
            setStatus("보냈습니다");
            return true;
        }
        if (CMD_STOP.matcher(t).matches()) {
            userStop();
            setStatus("마이크를 껐습니다");
            return true;
        }
        m = CMD_REPLACE.matcher(t);
        if (m.matches()) {
            String from = m.group(1).trim(), to = m.group(3).trim();
            CharSequence b = ic.getTextBeforeCursor(1000, 0);
            String text = b == null ? "" : b.toString();
            int idx = text.lastIndexOf(from);
            if (idx < 0) idx = text.replace(" ", "").isEmpty() ? -1 : indexIgnoringSpaces(text, from);
            if (idx >= 0) {
                String tail = text.substring(idx);
                int fromLen = from.length();
                if (!tail.startsWith(from)) fromLen = spanIgnoringSpaces(tail, from);
                String newTail = to + tail.substring(fromLen);
                lastEditAt = SystemClock.uptimeMillis();
                ic.beginBatchEdit();
                ic.deleteSurroundingText(tail.length(), 0);
                ic.commitText(newTail, 1);
                wordBufValid = false;
                ic.endBatchEdit();
                setStatus("'" + from + "' → '" + to + "' 바꿨습니다");
            } else {
                setStatus("'" + from + "'을(를) 찾지 못했습니다");
            }
            return true;
        }
        return false;
    }

    /** 띄어쓰기를 무시하고 찾은 자리 (말로는 띄어쓰기가 다르게 들어오기 쉬움). */
    private static int indexIgnoringSpaces(String text, String word) {
        String w = word.replace(" ", "");
        if (w.isEmpty()) return -1;
        for (int i = text.length() - 1; i >= 0; i--) {
            if (spanIgnoringSpaces(text.substring(i), w) > 0) return i;
        }
        return -1;
    }

    private static int spanIgnoringSpaces(String s, String word) {
        String w = word.replace(" ", "");
        int j = 0, i = 0;
        while (i < s.length() && j < w.length()) {
            char c = s.charAt(i);
            if (c == ' ' && j > 0) {
                i++;
                continue;
            }
            if (c != w.charAt(j)) return 0;
            i++;
            j++;
        }
        return j == w.length() ? i : 0;
    }

    private void commitFinal(String raw) {
        InputConnection ic = getCurrentInputConnection();
        if (ic != null && isVoiceCommand(raw)) {
            // 화면에 보이던 받아쓰기 글을 먼저 지우고 명령을 실행한다.
            if (composingVoice) ic.commitText("", 1);
            composingVoice = false;
            lastPartial = "";
            voiceCommand(raw, ic);
            handler.postDelayed(clearStatus, 2500);
            return;
        }
        String out = TextProcessor.apply(raw, dict, punct);
        if (Store.flagOn(this, "strip_fillers", true)) out = TextProcessor.stripFillers(out);
        // 말로 입력한 글에도 맞춤법·띄어쓰기·조사 교정 (되요→돼요, 할수있다→할 수 있다 등)
        if (autoCorrect && words != null) out = words.grammarText(out);
        if (ic != null) {
            if (!composingVoice) {
                commitAll();
                segNeedSpace = needSpaceBefore(ic);
            }
            if (out.isEmpty()) {
                if (composingVoice) ic.commitText("", 1);
            } else {
                boolean space = segNeedSpace && !TextProcessor.startsAttached(out);
                lastVoiceOut = (space ? " " : "") + out;
                ic.commitText(lastVoiceOut, 1);
                int auto = Store.isAiOn(this) ? Store.getAiAuto(this) : 0;
                if (auto > 0 && !secureMode && !shared() && !Store.getAiKey(this).isEmpty()) aiRun(auto, lastVoiceOut, false);
                if (easy()) {
                    setStatus("✅ 입력되었습니다");
                    handler.postDelayed(clearStatus, 2500);
                    say("입력되었습니다", null);
                }
                wordBufValid = false;
                if (suggestOn && !fieldNoLearn && !secureMode && words != null) {
                    final Words wd = words;
                    final String said = out;
                    work(new Runnable() {
                        @Override
                        public void run() {
                            wd.learnText(said);
                        }
                    });
                }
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
        handler.removeCallbacks(goBack);
        returnArmed = micOnly && !micOnlyKeys && Store.flagOn(this, "mic_only_return", true);
        if (returnArmed) continuous = false;   // 한 번 말하고 돌아간다
        wantListening = true;
        errorStreak = 0;
        heardAny = false;
        speaking = false;
        lastHeardAt = SystemClock.elapsedRealtime();
        suggestions = new ArrayList<>();
        updateMic();
        if (easy()) {
            continuous = false;                 // 한 번에 한 답씩
            setStatus("🎤 말씀하세요");
            if (micOnly && !micOnlyKeys) setBigHint("🎤 말씀하세요. 다 말하면 잠시 기다리세요.");
            say("말씀하세요", new Runnable() {
                @Override
                public void run() {
                    if (!wantListening) return;
                    lastHeardAt = SystemClock.elapsedRealtime();
                    startSession();
                    handler.removeCallbacks(silenceCheck);
                    handler.postDelayed(silenceCheck, 200);
                }
            });
            return;
        }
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
            if (Store.flagOn(this, "offline_only", false)) {
                intent.putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true);   // 서버로 보내지 않고 휴대폰 안에서
            }
            if (Build.VERSION.SDK_INT >= 34 && Store.flagOn(this, "lang_detect", false)) {
                ArrayList<String> langs = new ArrayList<>();
                langs.add("ko-KR");
                langs.add("en-US");
                intent.putExtra("android.speech.extra.ENABLE_LANGUAGE_DETECTION", true);
                intent.putStringArrayListExtra("android.speech.extra.LANGUAGE_DETECTION_ALLOWED_LANGUAGES", langs);
                intent.putExtra("android.speech.extra.ENABLE_LANGUAGE_SWITCH", "balanced");
                intent.putStringArrayListExtra("android.speech.extra.LANGUAGE_SWITCH_ALLOWED_LANGUAGES", langs);
            }
            if (Build.VERSION.SDK_INT >= 33 && Store.flagOn(this, "auto_punct", false)) {
                intent.putExtra("android.speech.extra.ENABLE_FORMATTING", "quality");   // 지원 엔진만 문장부호 자동
            }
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
        if (Store.flagOn(this, "offline_only", false) && Build.VERSION.SDK_INT >= 31) {
            try {
                if (SpeechRecognizer.isOnDeviceRecognitionAvailable(this)) {
                    return SpeechRecognizer.createOnDeviceSpeechRecognizer(this);
                }
            } catch (RuntimeException ignored) {
            }
        }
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
        handler.removeCallbacks(repeatRunnable);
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
        if (bigMic != null && micPanel != null && micPanel.getVisibility() == View.VISIBLE) {
            bigMic.setScaleX(scale);
            bigMic.setScaleY(scale);
        }
        if (barMic != null && micBarShowing) {
            barMic.setScaleX(scale);
            barMic.setScaleY(scale);
        }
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
                failStop(Store.flagOn(this, "offline_only", false)
                        ? "한국어 오프라인 음성팩이 없습니다. 휴대폰 설정에서 받거나 '인터넷 없이 받아쓰기'를 끄세요."
                        : getString(R.string.kb_error_language));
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
