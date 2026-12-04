package com.rohslaw.voicekeyboard;

import android.app.Service;
import android.content.Intent;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.Looper;
import android.os.Message;
import android.os.Messenger;
import android.os.Process;
import android.os.RemoteException;

import java.io.File;
import java.util.ArrayList;
import java.util.List;

/**
 * 고급 교정(Kiwi)을 키보드와 다른 프로세스(:kiwi)에서 돌린다.
 * Kiwi는 메모리를 많이 써서, 키보드와 떨어뜨려 두어야 타이핑이 느려지거나 키보드가 꺼지지 않는다.
 * 3분 동안 요청이 없으면 모델을 내려놓아 메모리를 돌려준다.
 */
public class KiwiService extends Service {

    static final int MSG_CHECK = 1;
    static final String KEY_TEXT = "text";
    static final String KEY_ID = "id";
    static final String KEY_STARTS = "starts", KEY_ENDS = "ends", KEY_ORIGS = "origs", KEY_FIXES = "fixes", KEY_COSTS = "costs";
    static final String KEY_ERROR = "error";

    private static final long IDLE_MS = 3 * 60 * 1000;

    private HandlerThread thread;
    private Handler worker;
    private Messenger messenger;
    private KiwiFix kiwi;

    private final Runnable unload = new Runnable() {
        @Override
        public void run() {
            closeKiwi();
        }
    };

    static File modelDir(android.content.Context c) {
        return new File(c.getFilesDir(), "kiwi_model");
    }

    static boolean modelReady(android.content.Context c) {
        File d = modelDir(c);
        return new File(d, "default.dict").exists() && new File(d, "sj.morph").exists();
    }

    @Override
    public void onCreate() {
        super.onCreate();
        thread = new HandlerThread("kiwi", Process.THREAD_PRIORITY_BACKGROUND);
        thread.start();
        worker = new Handler(thread.getLooper()) {
            @Override
            public void handleMessage(Message msg) {
                if (msg.what == MSG_CHECK) check(msg);
            }
        };
        messenger = new Messenger(worker);
    }

    private void check(Message msg) {
        removeCallbacksSafe();
        Bundle in = msg.getData();
        Bundle out = new Bundle();
        out.putInt(KEY_ID, in.getInt(KEY_ID));
        try {
            if (kiwi == null) {
                if (!modelReady(this)) throw new IllegalStateException("모델이 없습니다");
                kiwi = new KiwiFix(modelDir(this).getAbsolutePath());
            }
            List<KiwiFix.Edit> edits = kiwi.check(in.getString(KEY_TEXT, ""));
            int n = edits.size();
            int[] s = new int[n], e = new int[n];
            float[] c = new float[n];
            ArrayList<String> o = new ArrayList<>(), f = new ArrayList<>();
            for (int i = 0; i < n; i++) {
                KiwiFix.Edit x = edits.get(i);
                s[i] = x.start;
                e[i] = x.end;
                c[i] = x.cost;
                o.add(x.original);
                f.add(x.fixed);
            }
            out.putIntArray(KEY_STARTS, s);
            out.putIntArray(KEY_ENDS, e);
            out.putFloatArray(KEY_COSTS, c);
            out.putStringArrayList(KEY_ORIGS, o);
            out.putStringArrayList(KEY_FIXES, f);
        } catch (Throwable t) {
            out.putString(KEY_ERROR, String.valueOf(t.getMessage()));
        }
        Message reply = Message.obtain(null, MSG_CHECK);
        reply.setData(out);
        try {
            if (msg.replyTo != null) msg.replyTo.send(reply);
        } catch (RemoteException ignored) {
        }
        worker.postDelayed(unload, IDLE_MS);
    }

    private void removeCallbacksSafe() {
        worker.removeCallbacks(unload);
    }

    private void closeKiwi() {
        if (kiwi != null) {
            try {
                kiwi.close();
            } catch (Exception ignored) {
            }
            kiwi = null;
        }
    }

    @Override
    public IBinder onBind(Intent intent) {
        return messenger.getBinder();
    }

    @Override
    public void onDestroy() {
        worker.post(unload);
        thread.quitSafely();
        super.onDestroy();
    }

    /** 키보드 쪽에서 Kiwi에 글을 보내고 결과를 받는 도우미. */
    static final class Client {
        interface Result {
            void done(List<KiwiFix.Edit> edits, String error);
        }

        private final android.content.Context ctx;
        private Messenger remote;
        private boolean binding;
        private int nextId = 1;
        private final android.util.SparseArray<Result> waiting = new android.util.SparseArray<>();
        private final List<Message> pending = new ArrayList<>();
        private final Handler main = new Handler(Looper.getMainLooper());
        private final Messenger replies = new Messenger(new Handler(Looper.getMainLooper()) {
            @Override
            public void handleMessage(Message msg) {
                Bundle b = msg.getData();
                Result r = waiting.get(b.getInt(KEY_ID));
                if (r == null) return;
                waiting.remove(b.getInt(KEY_ID));
                String err = b.getString(KEY_ERROR);
                List<KiwiFix.Edit> list = new ArrayList<>();
                int[] s = b.getIntArray(KEY_STARTS), e = b.getIntArray(KEY_ENDS);
                float[] c = b.getFloatArray(KEY_COSTS);
                ArrayList<String> o = b.getStringArrayList(KEY_ORIGS), f = b.getStringArrayList(KEY_FIXES);
                if (s != null && e != null && c != null && o != null && f != null) {
                    for (int i = 0; i < s.length; i++) list.add(new KiwiFix.Edit(s[i], e[i], o.get(i), f.get(i), c[i]));
                }
                r.done(list, err);
            }
        });

        private final android.content.ServiceConnection conn = new android.content.ServiceConnection() {
            @Override
            public void onServiceConnected(android.content.ComponentName name, IBinder service) {
                remote = new Messenger(service);
                binding = false;
                for (Message m : pending) sendNow(m);
                pending.clear();
            }

            @Override
            public void onServiceDisconnected(android.content.ComponentName name) {
                remote = null;
                // 결과를 기다리던 요청은 실패로 끝낸다 (Kiwi 프로세스가 메모리 부족으로 꺼진 경우 등)
                for (int i = 0; i < waiting.size(); i++) waiting.valueAt(i).done(new ArrayList<KiwiFix.Edit>(), "Kiwi가 멈췄습니다");
                waiting.clear();
            }
        };

        Client(android.content.Context c) {
            ctx = c.getApplicationContext();
        }

        /** 글을 검사한다. 결과는 메인 스레드에서 받는다. timeoutMs 안에 답이 없으면 실패로 끝낸다. */
        void check(String text, long timeoutMs, final Result result) {
            final int id = nextId++;
            waiting.put(id, result);
            Message m = Message.obtain(null, MSG_CHECK);
            Bundle b = new Bundle();
            b.putInt(KEY_ID, id);
            b.putString(KEY_TEXT, text);
            m.setData(b);
            m.replyTo = replies;
            if (remote != null) {
                sendNow(m);
            } else {
                pending.add(m);
                if (!binding) {
                    binding = ctx.bindService(new Intent(ctx, KiwiService.class), conn, android.content.Context.BIND_AUTO_CREATE);
                    if (!binding) {
                        waiting.remove(id);
                        result.done(new ArrayList<KiwiFix.Edit>(), "Kiwi를 시작할 수 없습니다");
                        return;
                    }
                }
            }
            main.postDelayed(new Runnable() {
                @Override
                public void run() {
                    Result r = waiting.get(id);
                    if (r != null) {
                        waiting.remove(id);
                        r.done(new ArrayList<KiwiFix.Edit>(), "시간이 오래 걸려 그만두었습니다");
                    }
                }
            }, timeoutMs);
        }

        private void sendNow(Message m) {
            try {
                remote.send(m);
            } catch (RemoteException e) {
                remote = null;
            }
        }

        void release() {
            if (remote != null || binding) {
                try {
                    ctx.unbindService(conn);
                } catch (RuntimeException ignored) {
                }
            }
            remote = null;
            binding = false;
        }
    }
}
