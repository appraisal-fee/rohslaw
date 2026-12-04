package com.rohslaw.voicekeyboard;

import android.Manifest;
import android.accessibilityservice.AccessibilityService;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.provider.Settings;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.text.TextUtils;
import android.util.DisplayMetrics;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.HapticFeedbackConstants;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityEvent;
import android.view.accessibility.AccessibilityNodeInfo;
import android.view.accessibility.AccessibilityWindowInfo;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.List;

/**
 * 떠 있는 마이크: 다른 키보드(삼성 천지인 등)가 뜨면 그 위에 마이크 버튼을 띄우고,
 * 말한 내용을 지금 선택된 입력칸에 넣는다. 화면 내용은 저장하거나 밖으로 보내지 않는다.
 */
public class MicOverlayService extends AccessibilityService implements RecognitionListener {

    private static final long IDLE_LIMIT_MS = 60_000L;
    private static final long FINISH_WAIT_MS = 2_000L;
    private static final int SIZE_DP = 56;

    private final Handler handler = new Handler(Looper.getMainLooper());

    private WindowManager wm;
    private LinearLayout bar;
    private TextView bubble;
    private FrameLayout micButton;
    private ImageView micIcon;
    private WindowManager.LayoutParams barParams;
    private boolean barShown;
    private int imeTop = -1;

    private LinearLayout phrasePanel;
    private boolean phraseShown;

    private SpeechRecognizer recognizer;
    private boolean wantListening;
    private boolean sessionActive;
    private String lastPartial = "";
    private long lastHeardAt;
    private int errorStreak;
    private List<String[]> dict = new ArrayList<>();
    private boolean punct = true;
    private boolean continuous = true;

    // 끌어서 옮기기
    private float downX, downY;
    private int startX, startY;
    private boolean dragging, longFired;

    private final Runnable updateRunnable = new Runnable() {
        @Override
        public void run() {
            update();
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
                if (!lastPartial.isEmpty()) insertRecognized(lastPartial);
                cancelSession();
            }
            idle(null);
        }
    };

    private final Runnable hideBubble = new Runnable() {
        @Override
        public void run() {
            if (!wantListening && !sessionActive && bubble != null) bubble.setVisibility(View.GONE);
        }
    };

    private final Runnable longPress = new Runnable() {
        @Override
        public void run() {
            if (dragging) return;
            longFired = true;
            micButton.performHapticFeedback(HapticFeedbackConstants.LONG_PRESS);
            showPhrases();
        }
    };

    // ───────────────────────── 생명주기 ─────────────────────────

    @Override
    protected void onServiceConnected() {
        super.onServiceConnected();
        wm = (WindowManager) getSystemService(Context.WINDOW_SERVICE);
        buildBar();
        scheduleUpdate();
    }

    @Override
    public void onAccessibilityEvent(AccessibilityEvent event) {
        scheduleUpdate();
    }

    @Override
    public void onInterrupt() {
    }

    @Override
    public boolean onUnbind(Intent intent) {
        cleanup();
        return super.onUnbind(intent);
    }

    @Override
    public void onDestroy() {
        cleanup();
        super.onDestroy();
    }

    private void cleanup() {
        hardStop(false);
        destroyRecognizer();
        hidePhrases();
        hideBar();
        handler.removeCallbacksAndMessages(null);
    }

    private void scheduleUpdate() {
        handler.removeCallbacks(updateRunnable);
        handler.postDelayed(updateRunnable, 120);
    }

    // ───────────────────────── 보이기·숨기기 ─────────────────────────

    private void update() {
        Rect ime = findImeBounds();
        boolean show = ime != null && Store.isOverlayOn(this) && !ourKeyboardActive() && !passwordFocused();
        if (!show) {
            if (wantListening || sessionActive) hardStop(true);
            hidePhrases();
            hideBar();
            return;
        }
        imeTop = ime.top;
        placeBar();
        showBar();
    }

    private Rect findImeBounds() {
        try {
            for (AccessibilityWindowInfo w : getWindows()) {
                if (w.getType() != AccessibilityWindowInfo.TYPE_INPUT_METHOD) continue;
                Rect r = new Rect();
                w.getBoundsInScreen(r);
                if (r.height() > dp(40)) return r;
            }
        } catch (RuntimeException ignored) {
        }
        return null;
    }

    private boolean ourKeyboardActive() {
        String current = Settings.Secure.getString(getContentResolver(), Settings.Secure.DEFAULT_INPUT_METHOD);
        return current != null && current.startsWith(getPackageName() + "/");
    }

    private boolean passwordFocused() {
        AccessibilityNodeInfo node = focusedInput();
        return node != null && node.isPassword();
    }

    private AccessibilityNodeInfo focusedInput() {
        try {
            return findFocus(AccessibilityNodeInfo.FOCUS_INPUT);
        } catch (RuntimeException e) {
            return null;
        }
    }

    private void buildBar() {
        bar = new LinearLayout(this);
        bar.setOrientation(LinearLayout.HORIZONTAL);
        bar.setGravity(Gravity.CENTER_VERTICAL);

        bubble = new TextView(this);
        bubble.setTextColor(0xFFFFFFFF);
        bubble.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        bubble.setSingleLine(true);
        bubble.setEllipsize(TextUtils.TruncateAt.START);
        bubble.setMaxWidth(dp(230));
        bubble.setPadding(dp(12), dp(8), dp(12), dp(8));
        bubble.setBackground(round(0xE6202428, dp(18)));
        bubble.setVisibility(View.GONE);
        LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.WRAP_CONTENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        blp.rightMargin = dp(8);
        bar.addView(bubble, blp);

        micButton = new FrameLayout(this);
        micButton.setElevation(dp(6));
        micIcon = new ImageView(this);
        micIcon.setImageResource(R.drawable.ic_mic);
        micIcon.setColorFilter(0xFFFFFFFF);
        micButton.addView(micIcon, new FrameLayout.LayoutParams(dp(28), dp(28), Gravity.CENTER));
        micButton.setContentDescription("말로 입력");
        setLive(false);
        bar.addView(micButton, new LinearLayout.LayoutParams(dp(SIZE_DP), dp(SIZE_DP)));

        final int slop = ViewConfiguration.get(this).getScaledTouchSlop();
        micButton.setOnTouchListener(new View.OnTouchListener() {
            @Override
            public boolean onTouch(View v, MotionEvent e) {
                switch (e.getActionMasked()) {
                    case MotionEvent.ACTION_DOWN:
                        downX = e.getRawX();
                        downY = e.getRawY();
                        startX = barParams.x;
                        startY = barParams.y;
                        dragging = false;
                        longFired = false;
                        v.setAlpha(0.8f);
                        handler.postDelayed(longPress, 500);
                        return true;
                    case MotionEvent.ACTION_MOVE:
                        float dx = e.getRawX() - downX;
                        float dy = e.getRawY() - downY;
                        if (!dragging && !longFired && Math.hypot(dx, dy) > slop * 1.5) {
                            dragging = true;
                            handler.removeCallbacks(longPress);
                            hidePhrases();
                        }
                        if (dragging) {
                            int[] screen = screenSize();
                            barParams.x = clamp(Math.round(startX - dx), 0, screen[0] - dp(SIZE_DP));
                            barParams.y = clamp(Math.round(startY + dy), 0, screen[1] - dp(SIZE_DP));
                            safeUpdate(bar, barParams);
                        }
                        return true;
                    case MotionEvent.ACTION_UP:
                        v.setAlpha(1f);
                        handler.removeCallbacks(longPress);
                        if (dragging) {
                            Store.setOverlayRight(MicOverlayService.this, px2dp(barParams.x));
                            Store.setOverlayGap(MicOverlayService.this, px2dp(imeTop - dp(SIZE_DP) - barParams.y));
                        } else if (!longFired) {
                            v.performHapticFeedback(HapticFeedbackConstants.KEYBOARD_TAP);
                            hidePhrases();
                            toggleMic();
                        }
                        return true;
                    case MotionEvent.ACTION_CANCEL:
                        v.setAlpha(1f);
                        handler.removeCallbacks(longPress);
                        return true;
                    default:
                        return true;
                }
            }
        });

        barParams = overlayParams();
        barParams.gravity = Gravity.TOP | Gravity.RIGHT;
    }

    private WindowManager.LayoutParams overlayParams() {
        WindowManager.LayoutParams p = new WindowManager.LayoutParams(
                WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.WRAP_CONTENT,
                WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
                        | WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN
                        | WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS,
                PixelFormat.TRANSLUCENT);
        if (Build.VERSION.SDK_INT >= 30) p.setFitInsetsTypes(0);
        return p;
    }

    private void placeBar() {
        int[] screen = screenSize();
        int size = dp(SIZE_DP);
        barParams.x = clamp(dp(Store.getOverlayRight(this)), 0, screen[0] - size);
        barParams.y = clamp(imeTop - size - dp(Store.getOverlayGap(this)), 0, screen[1] - size);
        if (barShown) safeUpdate(bar, barParams);
        if (phraseShown) placePhrases();
    }

    private void showBar() {
        if (barShown) return;
        try {
            wm.addView(bar, barParams);
            barShown = true;
        } catch (RuntimeException ignored) {
        }
    }

    private void hideBar() {
        if (!barShown) return;
        try {
            wm.removeView(bar);
        } catch (RuntimeException ignored) {
        }
        barShown = false;
    }

    private void safeUpdate(View v, WindowManager.LayoutParams p) {
        try {
            wm.updateViewLayout(v, p);
        } catch (RuntimeException ignored) {
        }
    }

    private void setLive(boolean live) {
        micButton.setBackground(oval(live ? 0xFFC62828 : 0xFF1F5FBF));
        if (!live) {
            micIcon.setScaleX(1f);
            micIcon.setScaleY(1f);
        }
    }

    private void say(String text, boolean sticky) {
        handler.removeCallbacks(hideBubble);
        bubble.setText(text);
        bubble.setVisibility(View.VISIBLE);
        if (!sticky) handler.postDelayed(hideBubble, 2500);
    }

    // ───────────────────────── 문구 ─────────────────────────

    private void showPhrases() {
        hidePhrases();
        phrasePanel = new LinearLayout(this);
        phrasePanel.setOrientation(LinearLayout.VERTICAL);
        phrasePanel.setPadding(dp(6), dp(6), dp(6), dp(6));
        phrasePanel.setBackground(round(0xF2202428, dp(14)));

        ScrollView scroll = new ScrollView(this);
        LinearLayout list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(list);

        List<String[]> phrases = Store.getList(this, Store.PHRASES);
        for (final String[] p : phrases) {
            String title = p[0].trim().isEmpty() ? p[1] : p[0];
            list.addView(chip(title, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    hidePhrases();
                    insertText(p[1], false);
                }
            }));
        }
        list.addView(chip(phrases.isEmpty() ? "문구 등록하기" : "문구 편집", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                hidePhrases();
                Intent intent = new Intent(MicOverlayService.this, ListEditActivity.class);
                intent.putExtra(ListEditActivity.EXTRA_KIND, Store.PHRASES);
                intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                startActivity(intent);
            }
        }, 0xFFA9B0BC));

        int maxHeight = Math.min(dp(300), Math.max(dp(120), imeTop - dp(80)));
        phrasePanel.addView(scroll, new LinearLayout.LayoutParams(dp(220), LinearLayout.LayoutParams.WRAP_CONTENT));
        phrasePanel.measure(View.MeasureSpec.makeMeasureSpec(dp(232), View.MeasureSpec.AT_MOST),
                View.MeasureSpec.makeMeasureSpec(maxHeight, View.MeasureSpec.AT_MOST));
        if (phrasePanel.getMeasuredHeight() >= maxHeight) {
            scroll.setLayoutParams(new LinearLayout.LayoutParams(dp(220), maxHeight - dp(12)));
        }

        phrasePanel.setOnTouchListener(new View.OnTouchListener() {
            @Override
            public boolean onTouch(View v, MotionEvent e) {
                if (e.getActionMasked() == MotionEvent.ACTION_OUTSIDE) hidePhrases();
                return false;
            }
        });

        WindowManager.LayoutParams p = overlayParams();
        p.flags |= WindowManager.LayoutParams.FLAG_WATCH_OUTSIDE_TOUCH;
        p.gravity = Gravity.TOP | Gravity.RIGHT;
        phrasePanel.setTag(p);
        placePhrases();
        try {
            wm.addView(phrasePanel, p);
            phraseShown = true;
        } catch (RuntimeException ignored) {
        }
    }

    private void placePhrases() {
        if (phrasePanel == null) return;
        WindowManager.LayoutParams p = (WindowManager.LayoutParams) phrasePanel.getTag();
        int h = phrasePanel.getMeasuredHeight();
        if (h <= 0) {
            phrasePanel.measure(View.MeasureSpec.UNSPECIFIED, View.MeasureSpec.UNSPECIFIED);
            h = phrasePanel.getMeasuredHeight();
        }
        p.x = barParams.x;
        p.y = barParams.y - h - dp(8);
        if (p.y < 0) p.y = barParams.y + dp(SIZE_DP) + dp(8);
        if (phraseShown) safeUpdate(phrasePanel, p);
    }

    private void hidePhrases() {
        if (phraseShown && phrasePanel != null) {
            try {
                wm.removeView(phrasePanel);
            } catch (RuntimeException ignored) {
            }
        }
        phraseShown = false;
        phrasePanel = null;
    }

    private TextView chip(String text, View.OnClickListener listener) {
        return chip(text, listener, 0xFFFFFFFF);
    }

    private TextView chip(String text, View.OnClickListener listener, int color) {
        TextView t = new TextView(this);
        t.setText(text);
        t.setTextColor(color);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        t.setSingleLine(true);
        t.setEllipsize(TextUtils.TruncateAt.END);
        t.setGravity(Gravity.CENTER_VERTICAL);
        t.setMinHeight(dp(44));
        t.setPadding(dp(12), 0, dp(12), 0);
        t.setBackground(round(0xFF39404B, dp(10)));
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.setMargins(0, dp(3), 0, dp(3));
        t.setLayoutParams(lp);
        t.setOnClickListener(listener);
        return t;
    }

    // ───────────────────────── 글자 넣기 ─────────────────────────

    private void insertRecognized(String raw) {
        String out = TextProcessor.apply(raw, dict, punct);
        if (!out.isEmpty()) insertText(out, true);
        lastPartial = "";
    }

    /** 지금 선택된 입력칸의 커서 자리에 글자를 넣는다. */
    private void insertText(String text, boolean smartSpace) {
        AccessibilityNodeInfo node = focusedInput();
        if (node == null || !node.isEditable()) {
            say("입력칸을 찾지 못했습니다. 입력칸을 한 번 누른 뒤 다시 해 보세요", false);
            return;
        }
        CharSequence current = node.isShowingHintText() ? "" : node.getText();
        String s = current == null ? "" : current.toString();
        int a = node.getTextSelectionStart();
        int b = node.getTextSelectionEnd();
        if (a < 0 || b < 0 || a > s.length() || b > s.length()) {
            a = s.length();
            b = s.length();
        }
        if (a > b) {
            int t = a;
            a = b;
            b = t;
        }
        String before = s.substring(0, a);
        String after = s.substring(b);
        String insert = text;
        if (smartSpace && !before.isEmpty() && !Character.isWhitespace(before.charAt(before.length() - 1))
                && !TextProcessor.startsAttached(insert)) {
            insert = " " + insert;
        }

        Bundle args = new Bundle();
        args.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, before + insert + after);
        boolean ok = node.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, args);
        if (ok) {
            int pos = before.length() + insert.length();
            Bundle sel = new Bundle();
            sel.putInt(AccessibilityNodeInfo.ACTION_ARGUMENT_SELECTION_START_INT, pos);
            sel.putInt(AccessibilityNodeInfo.ACTION_ARGUMENT_SELECTION_END_INT, pos);
            node.performAction(AccessibilityNodeInfo.ACTION_SET_SELECTION, sel);
        } else {
            // 글자를 바로 바꿀 수 없는 입력칸: 붙여넣기로 넣는다.
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("말로 쓰는 키보드", insert));
            ok = node.performAction(AccessibilityNodeInfo.ACTION_PASTE);
        }
        if (!ok) {
            say("이 입력칸에는 글자를 넣지 못했습니다. 키보드를 '말로 쓰는 키보드'로 바꿔 써 주세요", false);
        } else if (!wantListening) {
            say("입력함: " + insert.replace('\n', ' ').trim(), false);
        }
    }

    // ───────────────────────── 음성 인식 ─────────────────────────

    private void toggleMic() {
        handler.removeCallbacks(finishFallback);
        if (wantListening) {
            userStop();
            return;
        }
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            say("마이크 권한이 필요합니다. 앱에서 허용해 주세요", false);
            Intent intent = new Intent(this, MainActivity.class);
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            startActivity(intent);
            return;
        }
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            say("음성 인식 기능을 찾지 못했습니다. Google 앱을 확인해 주세요", false);
            return;
        }
        if (sessionActive) cancelSession();
        dict = Store.getList(this, Store.DICT);
        punct = Store.isPunct(this);
        continuous = Store.isContinuous(this);
        wantListening = true;
        errorStreak = 0;
        lastPartial = "";
        lastHeardAt = SystemClock.elapsedRealtime();
        setLive(true);
        say("준비 중…", true);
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
            failStop("음성 인식을 시작하지 못했습니다");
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

    private void userStop() {
        wantListening = false;
        handler.removeCallbacks(startRunnable);
        setLive(false);
        if (sessionActive && recognizer != null) {
            say("마무리하는 중…", true);
            try {
                recognizer.stopListening();
            } catch (RuntimeException ignored) {
            }
            handler.postDelayed(finishFallback, FINISH_WAIT_MS);
        } else {
            idle(null);
        }
    }

    /** 키보드가 닫히는 등 바로 멈춰야 할 때. 들은 말이 있으면 넣는다. */
    private void hardStop(boolean keepHeard) {
        wantListening = false;
        handler.removeCallbacks(startRunnable);
        handler.removeCallbacks(finishFallback);
        if (keepHeard && !lastPartial.isEmpty()) insertRecognized(lastPartial);
        lastPartial = "";
        cancelSession();
        if (micButton != null) setLive(false);
        if (bubble != null) bubble.setVisibility(View.GONE);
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

    private void idle(String message) {
        handler.removeCallbacks(finishFallback);
        wantListening = false;
        setLive(false);
        if (message != null) {
            say(message, false);
        } else {
            handler.removeCallbacks(hideBubble);
            handler.postDelayed(hideBubble, 1500);
        }
    }

    private void failStop(String message) {
        handler.removeCallbacks(startRunnable);
        destroyRecognizer();
        idle(message);
    }

    private void afterSession(String idleMessage) {
        handler.removeCallbacks(finishFallback);
        if (!wantListening) {
            idle(null);
            return;
        }
        if (!continuous) {
            idle(idleMessage);
            return;
        }
        if (SystemClock.elapsedRealtime() - lastHeardAt > IDLE_LIMIT_MS) {
            idle("1분 동안 말씀이 없어 멈췄습니다");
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
        if (wantListening && lastPartial.isEmpty()) say("듣는 중… 말씀하세요", true);
    }

    @Override
    public void onBeginningOfSpeech() {
        lastHeardAt = SystemClock.elapsedRealtime();
    }

    @Override
    public void onRmsChanged(float rmsdB) {
        if (!wantListening) return;
        float scale = 1f + Math.max(0f, Math.min(rmsdB, 10f)) / 25f;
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
        lastPartial = text;
        lastHeardAt = SystemClock.elapsedRealtime();
        say(text, true);
    }

    @Override
    public void onResults(Bundle results) {
        if (!sessionActive) return;
        sessionActive = false;
        String text = firstResult(results);
        if (text.isEmpty()) text = lastPartial;
        if (!text.isEmpty()) {
            lastHeardAt = SystemClock.elapsedRealtime();
            insertRecognized(text);
        }
        if (wantListening) say("듣는 중… 말씀하세요", true);
        errorStreak = 0;
        afterSession(null);
    }

    @Override
    public void onError(int error) {
        if (!sessionActive) return;
        sessionActive = false;
        if (!lastPartial.isEmpty()) insertRecognized(lastPartial);
        if (!wantListening) {
            afterSession(null);
            return;
        }
        switch (error) {
            case SpeechRecognizer.ERROR_NO_MATCH:
            case SpeechRecognizer.ERROR_SPEECH_TIMEOUT:
                afterSession("말씀이 들리지 않았습니다");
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
                failStop("음성 인식 오류가 났습니다 (코드 " + error + ")");
                return;
            case SpeechRecognizer.ERROR_AUDIO:
            case SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS:
                failStop("마이크를 쓸 수 없습니다. 앱에서 마이크 권한을 확인해 주세요");
                return;
            case SpeechRecognizer.ERROR_NETWORK:
            case SpeechRecognizer.ERROR_NETWORK_TIMEOUT:
                failStop("네트워크 연결을 확인해 주세요");
                return;
            case 12: // ERROR_LANGUAGE_NOT_SUPPORTED
            case 13: // ERROR_LANGUAGE_UNAVAILABLE
                failStop("한국어 인식을 쓸 수 없습니다. 앱 설정에서 다른 인식 엔진을 골라 주세요");
                return;
            default:
                failStop("음성 인식 오류가 났습니다 (코드 " + error + ")");
        }
    }

    @Override
    public void onEvent(int eventType, Bundle params) {
    }

    // ───────────────────────── 도우미 ─────────────────────────

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private int px2dp(int px) {
        return Math.round(px / getResources().getDisplayMetrics().density);
    }

    private static int clamp(int v, int lo, int hi) {
        return Math.max(lo, Math.min(v, Math.max(lo, hi)));
    }

    @SuppressWarnings("deprecation")
    private int[] screenSize() {
        if (Build.VERSION.SDK_INT >= 30) {
            Rect r = wm.getCurrentWindowMetrics().getBounds();
            return new int[]{r.width(), r.height()};
        }
        DisplayMetrics dm = new DisplayMetrics();
        wm.getDefaultDisplay().getRealMetrics(dm);
        return new int[]{dm.widthPixels, dm.heightPixels};
    }

    private static GradientDrawable oval(int color) {
        GradientDrawable d = new GradientDrawable();
        d.setShape(GradientDrawable.OVAL);
        d.setColor(color);
        return d;
    }

    private static GradientDrawable round(int color, int radius) {
        GradientDrawable d = new GradientDrawable();
        d.setColor(color);
        d.setCornerRadius(radius);
        return d;
    }
}
