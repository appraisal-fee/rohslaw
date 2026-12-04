package com.rohslaw.voicekeyboard;

import android.Manifest;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.inputmethodservice.InputMethodService;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.text.InputType;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputConnection;
import android.view.inputmethod.InputMethodManager;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.List;

/** 말로 입력하는 보조 키보드. */
public class VoiceKeyboardService extends InputMethodService implements RecognitionListener {

    private static final long IDLE_LIMIT_MS = 60_000L;
    private static final long FINISH_WAIT_MS = 2_000L;

    private final Handler handler = new Handler(Looper.getMainLooper());

    private TextView statusView;
    private LinearLayout phraseRow;
    private View micKey;
    private ImageView micIcon;
    private TextView micLabel;
    private TextView contKey;

    private SpeechRecognizer recognizer;
    private boolean wantListening;
    private boolean sessionActive;
    private boolean composing;
    private boolean segNeedSpace;
    private String lastPartial = "";
    private long lastHeardAt;
    private int errorStreak;
    private boolean stoppedByUser;

    private List<String[]> dict = new ArrayList<>();
    private boolean punct = true;
    private boolean continuous = true;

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
                if (composing) commitFinal(lastPartial);
                cancelSession();
            }
            showIdle(null);
            autoReturn();
        }
    };

    /** 말이 끝난 뒤 쓰던 키보드(삼성 키보드 등)로 돌아간다. */
    private final Runnable returnRunnable = new Runnable() {
        @Override
        public void run() {
            switchKeyboard(false);
        }
    };

    /** 키보드가 뜨자마자 듣기 시작한다. */
    private final Runnable autoStartRunnable = new Runnable() {
        @Override
        public void run() {
            if (wantListening || !isInputViewShown()) return;
            if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) return;
            toggleMic();
        }
    };

    private final Runnable backspaceRepeat = new Runnable() {
        @Override
        public void run() {
            sendDownUpKeyEvents(KeyEvent.KEYCODE_DEL);
            handler.postDelayed(this, 60);
        }
    };

    // ───────────────────────── 화면 ─────────────────────────

    @Override
    public View onCreateInputView() {
        View root = getLayoutInflater().inflate(R.layout.keyboard, null);
        statusView = root.findViewById(R.id.status);
        phraseRow = root.findViewById(R.id.phrase_row);
        micKey = root.findViewById(R.id.key_mic);
        micIcon = root.findViewById(R.id.mic_icon);
        micLabel = root.findViewById(R.id.mic_label);
        contKey = root.findViewById(R.id.key_cont);

        bindText(root, R.id.key_comma, ",");
        bindText(root, R.id.key_period, ".");
        bindText(root, R.id.key_question, "?");
        bindText(root, R.id.key_exclaim, "!");
        bindText(root, R.id.key_space, " ");

        micKey.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                tap(v);
                toggleMic();
            }
        });

        contKey.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                tap(v);
                continuous = !continuous;
                Store.setContinuous(VoiceKeyboardService.this, continuous);
                updateKeys();
            }
        });

        root.findViewById(R.id.key_settings).setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                tap(v);
                openSettings();
            }
        });

        root.findViewById(R.id.key_enter).setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                tap(v);
                interruptSegment();
                sendKeyChar('\n');
            }
        });

        View switchKey = root.findViewById(R.id.key_switch);
        switchKey.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                tap(v);
                switchKeyboard(true);
            }
        });
        switchKey.setOnLongClickListener(new View.OnLongClickListener() {
            @Override
            public boolean onLongClick(View v) {
                showPicker();
                return true;
            }
        });

        root.findViewById(R.id.key_backspace).setOnTouchListener(new View.OnTouchListener() {
            @Override
            public boolean onTouch(View v, MotionEvent e) {
                switch (e.getActionMasked()) {
                    case MotionEvent.ACTION_DOWN:
                        v.setPressed(true);
                        tap(v);
                        interruptSegment();
                        sendDownUpKeyEvents(KeyEvent.KEYCODE_DEL);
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

        loadData();
        updateKeys();
        showIdle(null);
        return root;
    }

    @Override
    public void onStartInputView(EditorInfo info, boolean restarting) {
        super.onStartInputView(info, restarting);
        loadData();
        updateKeys();
        if (!wantListening) showIdle(null);
        handler.removeCallbacks(autoStartRunnable);
        if (!restarting && !wantListening && Store.isAutoStart(this) && isSpeakable(info)) {
            handler.postDelayed(autoStartRunnable, 350);
        }
    }

    /** 비밀번호 칸처럼 말로 입력하면 안 되는 곳에서는 자동으로 듣지 않는다. */
    private boolean isSpeakable(EditorInfo info) {
        if (info == null) return false;
        int cls = info.inputType & InputType.TYPE_MASK_CLASS;
        if (cls != InputType.TYPE_CLASS_TEXT) return false;
        int variation = info.inputType & InputType.TYPE_MASK_VARIATION;
        return variation != InputType.TYPE_TEXT_VARIATION_PASSWORD
                && variation != InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD
                && variation != InputType.TYPE_TEXT_VARIATION_WEB_PASSWORD;
    }

    private void autoReturn() {
        handler.removeCallbacks(returnRunnable);
        if (Store.isAutoReturn(this)) handler.postDelayed(returnRunnable, 300);
    }

    @Override
    public void onFinishInputView(boolean finishingInput) {
        hardStop();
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

    private void bindText(View root, int id, final String text) {
        root.findViewById(id).setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                tap(v);
                typeText(text);
            }
        });
    }

    private void tap(View v) {
        v.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);
    }

    private void loadData() {
        dict = Store.getList(this, Store.DICT);
        punct = Store.isPunct(this);
        continuous = Store.isContinuous(this);
        buildPhraseRow(Store.getList(this, Store.PHRASES));
    }

    private void buildPhraseRow(List<String[]> phrases) {
        if (phraseRow == null) return;
        phraseRow.removeAllViews();
        if (phrases.isEmpty()) {
            phraseRow.addView(makeChip(getString(R.string.kb_no_phrase), new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    openSettings();
                }
            }));
            return;
        }
        for (final String[] p : phrases) {
            String title = p[0].trim().isEmpty() ? p[1] : p[0];
            phraseRow.addView(makeChip(title, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    tap(v);
                    typeText(p[1]);
                }
            }));
        }
    }

    private TextView makeChip(String title, View.OnClickListener listener) {
        TextView chip = new TextView(this);
        chip.setText(title);
        chip.setSingleLine(true);
        chip.setMaxEms(10);
        chip.setEllipsize(android.text.TextUtils.TruncateAt.END);
        chip.setGravity(Gravity.CENTER);
        chip.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        chip.setTextColor(getColor(R.color.kb_text));
        chip.setBackgroundResource(R.drawable.key_bg);
        chip.setPadding(dp(17), 0, dp(17), 0);
        chip.setMinWidth(dp(70));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.MATCH_PARENT);
        chip.setLayoutParams(lp);
        chip.setOnClickListener(listener);
        return chip;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private void updateKeys() {
        if (contKey != null) {
            contKey.setText(continuous ? R.string.kb_cont_on : R.string.kb_cont_off);
            contKey.setTextColor(getColor(continuous ? R.color.kb_accent : R.color.kb_text_sub));
        }
        if (micKey != null) {
            micKey.setBackgroundResource(wantListening ? R.drawable.key_mic_on : R.drawable.key_mic);
            micLabel.setText(wantListening ? R.string.kb_mic_stop : R.string.kb_mic_start);
            if (!wantListening) {
                micIcon.setScaleX(1f);
                micIcon.setScaleY(1f);
            }
        }
    }

    private void setStatus(CharSequence text) {
        if (statusView != null) statusView.setText(text);
    }

    private void showIdle(String message) {
        updateKeys();
        setStatus(message != null ? message : getString(R.string.kb_idle));
    }

    // ───────────────────────── 글자 넣기 ─────────────────────────

    private void typeText(String text) {
        interruptSegment();
        InputConnection ic = getCurrentInputConnection();
        if (ic != null) ic.commitText(text, 1);
    }

    /** 손으로 키를 누르면, 말하던 구간을 확정하고 인식을 새로 시작한다 (글자 중복 방지). */
    private void interruptSegment() {
        if (!composing) return;
        commitFinal(lastPartial);
        if (sessionActive) {
            cancelSession();
            if (wantListening) handler.postDelayed(startRunnable, 200);
        }
    }

    private boolean needSpaceBefore(InputConnection ic) {
        CharSequence before = ic.getTextBeforeCursor(1, 0);
        return before != null && before.length() > 0 && !Character.isWhitespace(before.charAt(0));
    }

    private void showPartial(String partial) {
        InputConnection ic = getCurrentInputConnection();
        if (ic == null || partial.isEmpty()) return;
        if (!composing) {
            segNeedSpace = needSpaceBefore(ic);
            composing = true;
        }
        lastPartial = partial;
        ic.setComposingText((segNeedSpace ? " " : "") + partial, 1);
    }

    private void commitFinal(String raw) {
        InputConnection ic = getCurrentInputConnection();
        String out = TextProcessor.apply(raw, dict, punct);
        if (ic != null) {
            if (!composing) segNeedSpace = needSpaceBefore(ic);
            if (out.isEmpty()) {
                if (composing) ic.commitText("", 1);
            } else {
                boolean space = segNeedSpace && !TextProcessor.startsAttached(out);
                ic.commitText((space ? " " : "") + out, 1);
            }
        }
        composing = false;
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
        if (sessionActive) cancelSession();
        handler.removeCallbacks(returnRunnable);
        stoppedByUser = false;
        wantListening = true;
        errorStreak = 0;
        lastHeardAt = SystemClock.elapsedRealtime();
        updateKeys();
        setStatus(getString(R.string.kb_preparing));
        startSession();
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
        stoppedByUser = true;
        handler.removeCallbacks(startRunnable);
        updateKeys();
        if (sessionActive && recognizer != null) {
            setStatus(getString(R.string.kb_finishing));
            try {
                recognizer.stopListening();
            } catch (RuntimeException ignored) {
            }
            handler.postDelayed(finishFallback, FINISH_WAIT_MS);
        } else {
            showIdle(null);
            autoReturn();
        }
    }

    /** 키보드가 닫히는 등 즉시 멈춰야 할 때. */
    private void hardStop() {
        wantListening = false;
        stoppedByUser = false;
        handler.removeCallbacks(returnRunnable);
        handler.removeCallbacks(autoStartRunnable);
        handler.removeCallbacks(startRunnable);
        handler.removeCallbacks(finishFallback);
        handler.removeCallbacks(backspaceRepeat);
        if (composing) commitFinal(lastPartial);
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
            if (stoppedByUser) autoReturn();
            return;
        }
        if (!continuous) {
            wantListening = false;
            showIdle(idleMessage);
            // 받아 적은 말이 있을 때만 돌아간다. 아무 말도 못 들었으면 다시 누를 수 있게 남는다.
            if (idleMessage == null) autoReturn();
            return;
        }
        if (SystemClock.elapsedRealtime() - lastHeardAt > IDLE_LIMIT_MS) {
            wantListening = false;
            showIdle(getString(R.string.kb_idle_timeout));
            autoReturn();
            return;
        }
        handler.postDelayed(startRunnable, 120);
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
    }

    @Override
    public void onRmsChanged(float rmsdB) {
        if (micIcon == null || !wantListening) return;
        float level = Math.max(0f, Math.min(rmsdB, 10f));
        float scale = 1f + level / 25f;
        micIcon.setScaleX(scale);
        micIcon.setScaleY(scale);
    }

    @Override
    public void onBufferReceived(byte[] buffer) {
    }

    @Override
    public void onEndOfSpeech() {
    }

    @Override
    public void onPartialResults(Bundle partialResults) {
        if (!sessionActive) return;
        String text = firstResult(partialResults);
        if (text.isEmpty()) return;
        lastHeardAt = SystemClock.elapsedRealtime();
        showPartial(text);
    }

    @Override
    public void onResults(Bundle results) {
        if (!sessionActive) return;
        sessionActive = false;
        String text = firstResult(results);
        if (text.isEmpty()) text = lastPartial;
        if (!text.isEmpty()) lastHeardAt = SystemClock.elapsedRealtime();
        if (!text.isEmpty() || composing) commitFinal(text);
        errorStreak = 0;
        afterSession(null);
    }

    @Override
    public void onError(int error) {
        if (!sessionActive) return;
        sessionActive = false;
        if (composing) commitFinal(lastPartial);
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

    private void failStop(String message) {
        wantListening = false;
        handler.removeCallbacks(startRunnable);
        handler.removeCallbacks(finishFallback);
        handler.removeCallbacks(returnRunnable);
        destroyRecognizer();
        showIdle(message);
    }

    @Override
    public void onEvent(int eventType, Bundle params) {
    }

    // ───────────────────────── 기타 ─────────────────────────

    private void openSettings() {
        Intent intent = new Intent(this, MainActivity.class);
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        startActivity(intent);
    }

    private void showPicker() {
        InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
        if (imm != null) imm.showInputMethodPicker();
    }

    @SuppressWarnings("deprecation")
    private void switchKeyboard(boolean pickerIfFailed) {
        boolean switched = false;
        try {
            if (Build.VERSION.SDK_INT >= 28) {
                switched = switchToPreviousInputMethod();
            } else {
                InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
                if (imm != null && getWindow() != null && getWindow().getWindow() != null) {
                    switched = imm.switchToLastInputMethod(getWindow().getWindow().getAttributes().token);
                }
            }
        } catch (RuntimeException ignored) {
        }
        if (!switched && pickerIfFailed) showPicker();
    }
}
