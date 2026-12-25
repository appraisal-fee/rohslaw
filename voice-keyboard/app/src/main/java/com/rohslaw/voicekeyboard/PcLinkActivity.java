package com.rohslaw.voicekeyboard;

import android.Manifest;
import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothDevice;
import android.bluetooth.BluetoothManager;
import android.bluetooth.BluetoothSocket;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import java.util.UUID;

/**
 * PC에 말하기: 휴대폰 음성 인식(삼성·구글)으로 받아 적은 글을 블루투스로 PC의 '말로 쓰는 키보드 PC'에 보낸다.
 * PC 쪽에서 '휴대폰에서 받기'를 켜 두고, 휴대폰과 PC를 블루투스로 짝 맺어 두면 된다 (인터넷·와이파이 필요 없음).
 * 보내는 글: UTF-8 한 줄 ("T 글"), 연결 확인 "P".
 */
public class PcLinkActivity extends Activity {
    static final UUID SERVICE = UUID.fromString("6d616c6f-6b62-4f00-8e2c-3f0b5c1e7a01");   // PC 프로그램과 같은 값
    private static final int REQ_PERM = 31;

    private final Handler ui = new Handler(Looper.getMainLooper());
    private SharedPreferences sp;
    private TextView state, live, log;
    private Button pcButton, mic;
    private volatile BluetoothSocket socket;
    private volatile OutputStream out;
    private SpeechRecognizer recognizer;
    private boolean listening, wantListen;
    private String deviceAddr, deviceName;
    private final StringBuilder sent = new StringBuilder();

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        sp = getSharedPreferences("pclink", MODE_PRIVATE);
        deviceAddr = sp.getString("addr", null);
        deviceName = sp.getString("name", null);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);   // 말하는 동안 화면이 꺼지지 않게

        ScrollView scroll = new ScrollView(this);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(20), dp(20), dp(20), dp(20));
        scroll.addView(box);
        setContentView(scroll);

        TextView title = text(box, "PC에 말하기", 22, 0xFF1B1F26);
        title.setTypeface(title.getTypeface(), android.graphics.Typeface.BOLD);
        text(box, "휴대폰의 음성 인식으로 받아 적어 블루투스로 PC에 보냅니다. PC 프로그램 알림 영역 메뉴에서 "
                + "'휴대폰에서 받기'를 켜 두세요. 글은 PC에서 지정한 칸(핀)이나 커서가 있는 곳에 들어갑니다.", 13, 0xFF5C6573);

        pcButton = button(box, "PC 고르기", false);
        pcButton.setOnClickListener(v -> choosePc());
        state = text(box, "", 14, 0xFF1B1F26);

        mic = button(box, "🎤  말하기", true);
        mic.setTextSize(TypedValue.COMPLEX_UNIT_SP, 22);
        mic.setMinHeight(dp(110));
        mic.setOnClickListener(v -> toggleListen());

        live = text(box, "", 18, 0xFF1D4ED8);
        text(box, "보낸 글", 13, 0xFF5C6573).setPadding(0, dp(16), 0, 0);
        log = text(box, "", 15, 0xFF1B1F26);

        if (ensurePermissions()) start();
    }

    private boolean ensurePermissions() {
        List<String> need = new ArrayList<>();
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            need.add(Manifest.permission.RECORD_AUDIO);
        }
        if (Build.VERSION.SDK_INT >= 31
                && checkSelfPermission(Manifest.permission.BLUETOOTH_CONNECT) != PackageManager.PERMISSION_GRANTED) {
            need.add(Manifest.permission.BLUETOOTH_CONNECT);
        }
        if (need.isEmpty()) return true;
        requestPermissions(need.toArray(new String[0]), REQ_PERM);
        return false;
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] perms, int[] results) {
        super.onRequestPermissionsResult(code, perms, results);
        if (code != REQ_PERM) return;
        for (int r : results) {
            if (r != PackageManager.PERMISSION_GRANTED) {
                state.setText("마이크·근처 기기 권한이 있어야 PC에 보낼 수 있습니다");
                return;
            }
        }
        start();
    }

    private void start() {
        refreshState();
        if (deviceAddr == null) choosePc();
        else connect();
    }

    private BluetoothAdapter adapter() {
        BluetoothManager m = getSystemService(BluetoothManager.class);
        return m == null ? null : m.getAdapter();
    }

    @SuppressLint("MissingPermission")
    private void choosePc() {
        BluetoothAdapter a = adapter();
        if (a == null) {
            state.setText("이 휴대폰은 블루투스를 쓸 수 없습니다");
            return;
        }
        if (!a.isEnabled()) {
            state.setText("블루투스를 켜 주세요");
            try {
                startActivity(new Intent(BluetoothAdapter.ACTION_REQUEST_ENABLE));
            } catch (Exception ignored) {
            }
            return;
        }
        Set<BluetoothDevice> bonded;
        try {
            bonded = a.getBondedDevices();
        } catch (SecurityException e) {
            state.setText("근처 기기 권한이 필요합니다");
            return;
        }
        final List<BluetoothDevice> list = new ArrayList<>(bonded);
        if (list.isEmpty()) {
            new AlertDialog.Builder(this)
                    .setTitle("짝 맺은 PC가 없습니다")
                    .setMessage("휴대폰 설정 › 연결 › 블루투스에서 PC와 먼저 짝을 맺어 주세요. "
                            + "(PC: 설정 › 블루투스 및 장치 › 장치 추가)")
                    .setPositiveButton("블루투스 설정", (d, w) -> startActivity(new Intent(android.provider.Settings.ACTION_BLUETOOTH_SETTINGS)))
                    .setNegativeButton("닫기", null)
                    .show();
            return;
        }
        String[] names = new String[list.size()];
        for (int i = 0; i < list.size(); i++) {
            String n = list.get(i).getName();
            names[i] = (n == null ? "(이름 없음)" : n);
        }
        new AlertDialog.Builder(this)
                .setTitle("글을 보낼 PC")
                .setItems(names, (d, i) -> {
                    deviceAddr = list.get(i).getAddress();
                    deviceName = names[i];
                    sp.edit().putString("addr", deviceAddr).putString("name", deviceName).apply();
                    disconnect();
                    connect();
                })
                .show();
    }

    @SuppressLint("MissingPermission")
    private void connect() {
        final BluetoothAdapter a = adapter();
        if (a == null || deviceAddr == null) return;
        setState("연결하는 중… (" + deviceName + ")");
        new Thread(() -> {
            BluetoothSocket s = null;
            try {
                a.cancelDiscovery();
                BluetoothDevice dev = a.getRemoteDevice(deviceAddr);
                s = dev.createRfcommSocketToServiceRecord(SERVICE);
                s.connect();
                socket = s;
                out = s.getOutputStream();
                setState("연결됨: " + deviceName + " · 말하기를 누르세요");
                readLoop(s);
            } catch (Exception e) {
                try {
                    if (s != null) s.close();
                } catch (Exception ignored) {
                }
                socket = null;
                out = null;
                setState("연결하지 못했습니다: PC 프로그램에서 '휴대폰에서 받기'를 켰는지, 블루투스가 켜져 있는지 확인하세요");
            }
        }, "pc-link").start();
    }

    private void readLoop(BluetoothSocket s) {
        try {
            InputStream in = s.getInputStream();
            byte[] buf = new byte[64];
            while (in.read(buf) >= 0) {
                // PC는 연결 확인("P")에만 답한다
            }
        } catch (Exception ignored) {
        }
        if (socket == s) {
            socket = null;
            out = null;
            setState("연결이 끊겼습니다 · 'PC 고르기'로 다시 연결하세요");
        }
    }

    private void disconnect() {
        try {
            if (socket != null) socket.close();
        } catch (Exception ignored) {
        }
        socket = null;
        out = null;
    }

    private void send(final String text) {
        final OutputStream o = out;
        if (o == null) {
            setState("PC와 연결되어 있지 않아 보내지 못했습니다");
            return;
        }
        new Thread(() -> {
            try {
                byte[] b = ("T " + text.replace("\n", "\\n") + "\n").getBytes(StandardCharsets.UTF_8);
                synchronized (PcLinkActivity.this) {
                    o.write(b);
                    o.flush();
                }
                ui.post(() -> {
                    sent.insert(0, text + "\n");
                    if (sent.length() > 3000) sent.setLength(3000);
                    log.setText(sent);
                });
            } catch (Exception e) {
                disconnect();
                setState("보내지 못했습니다 · 연결이 끊겼습니다");
            }
        }).start();
    }

    // ───── 휴대폰 음성 인식 (삼성·구글: 휴대폰에 설정된 음성 인식) ─────

    private void toggleListen() {
        if (wantListen) {
            wantListen = false;
            stopListen();
        } else {
            wantListen = true;
            listen();
        }
        mic.setText(wantListen ? "⏹  멈춤" : "🎤  말하기");
    }

    private void listen() {
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            setState("이 휴대폰에 음성 인식이 없습니다 (Google 앱 또는 삼성 음성 입력 필요)");
            return;
        }
        if (recognizer == null) {
            recognizer = SpeechRecognizer.createSpeechRecognizer(this);
            recognizer.setRecognitionListener(new RecognitionListener() {
                @Override public void onReadyForSpeech(Bundle p) { live.setText("듣는 중…"); }
                @Override public void onBeginningOfSpeech() { }
                @Override public void onRmsChanged(float v) { }
                @Override public void onBufferReceived(byte[] b) { }
                @Override public void onEndOfSpeech() { }
                @Override public void onEvent(int t, Bundle p) { }

                @Override
                public void onPartialResults(Bundle r) {
                    ArrayList<String> l = r.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                    if (l != null && !l.isEmpty()) live.setText(l.get(0));
                }

                @Override
                public void onResults(Bundle r) {
                    listening = false;
                    ArrayList<String> l = r.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                    if (l != null && !l.isEmpty() && !l.get(0).trim().isEmpty()) {
                        String t = l.get(0).trim();
                        live.setText(t);
                        send(t);
                    }
                    if (wantListen) ui.postDelayed(PcLinkActivity.this::listen, 150);   // 계속 듣기
                }

                @Override
                public void onError(int error) {
                    listening = false;
                    if (wantListen && (error == SpeechRecognizer.ERROR_NO_MATCH
                            || error == SpeechRecognizer.ERROR_SPEECH_TIMEOUT || error == SpeechRecognizer.ERROR_CLIENT)) {
                        ui.postDelayed(PcLinkActivity.this::listen, 250);
                    } else if (wantListen) {
                        live.setText("음성 인식 오류 (" + error + ") · 다시 누르세요");
                        wantListen = false;
                        mic.setText("🎤  말하기");
                    }
                }
            });
        }
        Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "ko-KR");
        i.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
        if (Store.flagOn(this, "offline_only", false)) i.putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true);
        try {
            recognizer.startListening(i);
            listening = true;
        } catch (Exception e) {
            live.setText("음성 인식을 시작하지 못했습니다");
        }
    }

    private void stopListen() {
        if (recognizer != null) {
            try {
                recognizer.cancel();
            } catch (Exception ignored) {
            }
        }
        listening = false;
        live.setText("");
    }

    @Override
    protected void onDestroy() {
        wantListen = false;
        if (recognizer != null) recognizer.destroy();
        disconnect();
        super.onDestroy();
    }

    // ───── 화면 도우미 ─────

    private void refreshState() {
        pcButton.setText(deviceName == null ? "PC 고르기" : "PC: " + deviceName + "  (바꾸기)");
    }

    private void setState(final String s) {
        ui.post(() -> {
            state.setText(s);
            refreshState();
        });
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private TextView text(LinearLayout box, String s, int sp, int color) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        t.setTextColor(color);
        t.setLineSpacing(dp(3), 1f);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(8);
        box.addView(t, lp);
        return t;
    }

    private Button button(LinearLayout box, String s, boolean primary) {
        Button btn = new Button(this);
        btn.setText(s);
        btn.setAllCaps(false);
        btn.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        btn.setGravity(Gravity.CENTER);
        GradientDrawable g = new GradientDrawable();
        g.setCornerRadius(dp(12));
        g.setColor(primary ? 0xFF2563EB : 0xFFE5E7EB);
        btn.setBackground(g);
        btn.setTextColor(primary ? 0xFFFFFFFF : 0xFF1B1F26);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(14);
        box.addView(btn, lp);
        return btn;
    }
}
