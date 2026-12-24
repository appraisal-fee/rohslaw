package com.rohslaw.voicekeyboard;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 새 버전 알림·설치.
 * GitHub 배포 목록에서 가장 높은 voice-keyboard-v1.0.N 을 찾아 지금 버전(N = versionCode)과 비교한다.
 * 설치는 같은 서명의 APK를 휴대폰 설치 화면에 넘기는 방식이라 설정·사전·문구는 그대로 남는다.
 */
final class Updater {
    static final String RELEASES = "https://api.github.com/repos/appraisal-fee/rohslaw/releases?per_page=40";
    static final String APK_URL = "https://github.com/appraisal-fee/rohslaw/releases/download/voice-keyboard-v1.0.%d/voice-keyboard.apk";
    static final String PAGE = "https://appraisal-fee.github.io/rohslaw/voice-typing/";
    private static final Pattern TAG = Pattern.compile("^voice-keyboard-v1\\.0\\.(\\d+)$");
    private static final String PREFS = "update";
    private static final String CHANNEL = "update";
    static final String EXTRA_UPDATE = "show_update";

    interface Progress {
        void on(int percent);
    }

    private Updater() {
    }

    private static SharedPreferences sp(Context c) {
        return c.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    static boolean enabled(Context c) {
        return Store.flagOn(c, "update_check", true);
    }

    static int current(Context c) {
        try {
            PackageInfo info = c.getPackageManager().getPackageInfo(c.getPackageName(), 0);
            return (int) (Build.VERSION.SDK_INT >= 28 ? info.getLongVersionCode() : info.versionCode);
        } catch (PackageManager.NameNotFoundException e) {
            return 0;
        }
    }

    /** 마지막으로 확인한 최신 번호 (확인한 적 없으면 0). */
    static int known(Context c) {
        return sp(c).getInt("latest", 0);
    }

    static boolean newer(Context c) {
        return known(c) > current(c);
    }

    /** 지난 확인 뒤 hours 시간이 넘었는가. */
    static boolean due(Context c, int hours) {
        return System.currentTimeMillis() - sp(c).getLong("checked", 0) > hours * 3600_000L;
    }

    /** 인터넷으로 최신 번호를 확인한다 (화면 스레드에서 부르지 말 것). 실패하면 -1. */
    static int check(Context c) {
        HttpURLConnection con = null;
        try {
            con = (HttpURLConnection) new URL(RELEASES).openConnection();
            con.setConnectTimeout(8000);
            con.setReadTimeout(10000);
            con.setRequestProperty("Accept", "application/vnd.github+json");
            con.setRequestProperty("User-Agent", "voice-keyboard");
            if (con.getResponseCode() != 200) return -1;
            String body;
            try (InputStream in = con.getInputStream()) {
                body = new String(readAll(in), "UTF-8");
            }
            JSONArray arr = new JSONArray(body);
            int best = 0;
            for (int i = 0; i < arr.length(); i++) {
                JSONObject r = arr.getJSONObject(i);
                if (r.optBoolean("draft") || r.optBoolean("prerelease")) continue;
                Matcher m = TAG.matcher(r.optString("tag_name"));
                if (m.matches()) best = Math.max(best, Integer.parseInt(m.group(1)));
            }
            if (best <= 0) return -1;
            sp(c).edit().putInt("latest", best).putLong("checked", System.currentTimeMillis()).apply();
            return best;
        } catch (Exception e) {
            return -1;
        } finally {
            if (con != null) con.disconnect();
        }
    }

    private static byte[] readAll(InputStream in) throws java.io.IOException {
        java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream();
        byte[] buf = new byte[16384];
        int n;
        while ((n = in.read(buf)) > 0) out.write(buf, 0, n);
        return out.toByteArray();
    }

    static File apkFile(Context c) {
        File dir = new File(c.getCacheDir(), "update");
        //noinspection ResultOfMethodCallIgnored
        dir.mkdirs();
        return new File(dir, "voice-keyboard.apk");
    }

    /** 새 버전 APK를 받는다 (화면 스레드에서 부르지 말 것). */
    static File download(Context c, int build, Progress progress) throws Exception {
        File out = apkFile(c);
        File part = new File(out.getPath() + ".part");
        String url = String.format(java.util.Locale.ROOT, APK_URL, build);
        for (int hop = 0; hop < 5; hop++) {
            HttpURLConnection con = (HttpURLConnection) new URL(url).openConnection();
            con.setInstanceFollowRedirects(false);
            con.setConnectTimeout(10000);
            con.setReadTimeout(20000);
            con.setRequestProperty("User-Agent", "voice-keyboard");
            int code = con.getResponseCode();
            if (code >= 300 && code < 400) {          // github.com → 내려받기 서버로 넘겨준다
                url = new URL(new URL(url), con.getHeaderField("Location")).toString();
                con.disconnect();
                continue;
            }
            if (code != 200) {
                con.disconnect();
                throw new java.io.IOException("서버 응답 " + code);
            }
            long total = con.getContentLengthLong();
            try (InputStream in = con.getInputStream(); OutputStream o = new FileOutputStream(part)) {
                byte[] buf = new byte[65536];
                long got = 0;
                int n, last = -1;
                while ((n = in.read(buf)) > 0) {
                    o.write(buf, 0, n);
                    got += n;
                    if (total > 0 && progress != null) {
                        int p = (int) (got * 100 / total);
                        if (p != last) progress.on(last = p);
                    }
                }
            } finally {
                con.disconnect();
            }
            if (part.length() < 100_000) throw new java.io.IOException("받은 파일이 너무 작습니다");
            //noinspection ResultOfMethodCallIgnored
            out.delete();
            if (!part.renameTo(out)) throw new java.io.IOException("파일을 저장하지 못했습니다");
            return out;
        }
        throw new java.io.IOException("내려받기 주소를 찾지 못했습니다");
    }

    /** 이 앱이 설치 화면을 열 수 있는가 (안드로이드 8 이상은 '출처를 알 수 없는 앱' 허용이 필요). */
    static boolean canInstall(Context c) {
        return c.getPackageManager().canRequestPackageInstalls();
    }

    static Intent allowIntent(Context c) {
        return new Intent(android.provider.Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,
                Uri.parse("package:" + c.getPackageName()));
    }

    /** 휴대폰 설치 화면을 연다. 같은 서명이라 '업데이트'로 덮어쓴다. */
    static void install(Context c) {
        Intent i = new Intent(Intent.ACTION_VIEW);
        i.setDataAndType(UpdateProvider.uri(), "application/vnd.android.package-archive");
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
        c.startActivity(i);
    }

    /** 키보드가 뜰 때 하루 한 번 뒤에서 확인하고, 새 버전이면 알림을 한 번 띄운다. */
    static void backgroundCheck(final Context c) {
        if (!enabled(c) || Store.flagOn(c, "shared_device", false) || !due(c, 24)) return;
        sp(c).edit().putLong("checked", System.currentTimeMillis()).apply();   // 실패해도 하루 동안 다시 묻지 않는다
        final Context app = c.getApplicationContext();
        new Thread(new Runnable() {
            @Override
            public void run() {
                int latest = check(app);
                if (latest > current(app) && sp(app).getInt("notified", 0) < latest) {
                    if (notifyNew(app, latest)) sp(app).edit().putInt("notified", latest).apply();
                }
            }
        }, "update-check").start();
    }

    /** 알림 띄우기. 알림 권한이 없으면 false (설정 화면을 열 때 다시 알린다). */
    static boolean notifyNew(Context c, int latest) {
        if (Build.VERSION.SDK_INT >= 33
                && c.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            return false;
        }
        NotificationManager nm = c.getSystemService(NotificationManager.class);
        if (nm == null) return false;
        nm.createNotificationChannel(new NotificationChannel(CHANNEL, "새 버전 알림", NotificationManager.IMPORTANCE_DEFAULT));
        Intent open = new Intent(c, MainActivity.class).putExtra(EXTRA_UPDATE, true)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent pi = PendingIntent.getActivity(c, 7, open,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification n = new Notification.Builder(c, CHANNEL)
                .setSmallIcon(R.drawable.ic_mic)
                .setContentTitle("말로 쓰는 키보드 새 버전 1.0." + latest)
                .setContentText("눌러서 설치하세요. 설정·사전·문구는 그대로 남습니다.")
                .setContentIntent(pi)
                .setAutoCancel(true)
                .build();
        nm.notify(7, n);
        return true;
    }
}
