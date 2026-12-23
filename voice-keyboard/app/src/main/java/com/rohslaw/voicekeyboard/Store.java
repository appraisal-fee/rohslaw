package com.rohslaw.voicekeyboard;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Calendar;
import java.util.Iterator;
import java.util.List;
import java.util.Map;

/** 문구·교정 사전·옵션을 휴대폰 안에만 저장한다. */
public final class Store {

    public static final int PHRASES = 0;
    public static final int DICT = 1;
    public static final int SHORTCUTS = 2;
    public static final int SURVEY = 3;       // 동의서·설문 빠른 답 (공용 기기 모드)

    private static final String FILE = "store";
    private static final String K_PHRASES = "phrases";
    private static final String K_DICT = "dict";
    private static final String K_CONTINUOUS = "continuous";
    private static final String K_PUNCT = "punct";
    private static final String K_ENGINE = "engine";
    private static final String K_AUTO_RETURN = "auto_return";
    private static final String K_AUTO_START = "auto_start";
    private static final String K_READY = "ready";
    private static final String K_CLEANED = "cleaned_v2";
    private static final String K_CLEANED3 = "cleaned_v3";

    /** 지워야 할 낱말(병원·개인 이름 등)의 지문. 내용 대신 지문만 둔다. */
    private static final String[] PRIVATE_WORDS = {
            "1d8a7bfb7ead30278ab0abc9cc4f4838db7af01c71ca9b2a8bf77573d729c528",
            "1f5a0d3b085e0173a636cd58362fc65fd0928aa5eb83d3798e4f7751d7f52d42",
            "299b856f8a5f06b746bee1d0bf6625e664326a1c85b3e1bca37817001d56a23c",
            "45a07f39267ffa375d6ca6bd0c55b506e7a9d6f080233499e8334ced169e0ac5",
            "4f4c2d79c47ca512edb75c4d51ffb30e338f4220a6ca9ab12f925ed22ef2308c",
            "67568447fb0fb3806eabaefd09fa34fbe80e1fef263609a66498abf41decfb0f",
            "9053a17540836fcdc1bb0c87890dfa50d444274899c22030606e997ac7c9a1f5",
            "cc21e2f8fbf306fb5b7ea4f2d0d19ddde645fc972a32028e5402267571f27de9",
    };
    private static final String K_OVERLAY = "overlay_on";
    private static final String K_KO_LAYOUT = "ko_layout";
    private static final String K_SPACE_ONCE = "space_once";
    private static final String K_HAPTIC = "haptic";
    private static final String K_LANG = "lang";
    private static final String K_TOP_ROW = "top_row";
    private static final String K_SILENCE = "silence_ms";
    private static final String K_OVERLAY_RIGHT = "overlay_right";
    private static final String K_OVERLAY_GAP = "overlay_gap";

    /** 예전 버전이 기본으로 넣던 문구·사전(내용 대신 지문만 둔다). 고치지 않은 채 남아 있으면 지운다. */
    private static final String[] OLD_DEFAULTS = {
            "771aaf50e998672a48cde9efea67a9d55de29476f224e1e29bb18739276bd770",
            "566f71874d440d64744e68bbc115b4292c40a643addc941d5d6fe56884433bc6",
            "9405060df0c33ecff213cbb0530388bc910839344f46e6bc1e7deacfff74d084",
            "b6819902142f1dc58a4a1d6331afa3e8e5eb7ea82209df4641a88539c0c9b150",
            "eee53539cafba97701dcf1e365d2421f2a7518188d14f4a4acab35e02947b5bf",
            "4a7dab707521616f2168d4e8aea1f2656ec2faa7a4f56a8bea66b3c4e6f7b7fd",
    };

    private Store() {}

    private static SharedPreferences sp(Context c) {
        SharedPreferences p = c.getSharedPreferences(FILE, Context.MODE_PRIVATE);
        if (!p.getBoolean(K_READY, false)) {
            p.edit()
                    .putString(K_PHRASES, toJson(defaultPhrases()))
                    .putString(K_DICT, "[]")
                    .putBoolean(K_CONTINUOUS, true)
                    .putBoolean(K_PUNCT, true)
                    .putBoolean(K_READY, true)
                    .putBoolean(K_CLEANED, true)
                    .apply();
        }
        if (!p.getBoolean(K_CLEANED, false)) {
            List<String[]> phrases = removeOld(fromJson(p.getString(K_PHRASES, "[]")));
            boolean hasGreeting = false;
            for (String[] x : phrases) if ("인사".equals(x[0])) hasGreeting = true;
            if (!hasGreeting) phrases.add(0, new String[]{"인사", "안녕하세요."});
            List<String[]> dict = removeOld(fromJson(p.getString(K_DICT, "[]")));
            p.edit()
                    .putString(K_PHRASES, toJson(phrases))
                    .putString(K_DICT, toJson(dict))
                    .putBoolean(K_CLEANED, true)
                    .apply();
        }
        if (!p.getBoolean(K_CLEANED3, false)) {
            // 병원·개인 정보가 들어간 문구와 사전을 모두 지우고, 기본 인사말을 채운다.
            List<String[]> phrases = removePrivate(fromJson(p.getString(K_PHRASES, "[]")));
            for (String[] d : defaultPhrases()) {
                boolean has = false;
                for (String[] x : phrases) if (x[1].equals(d[1])) has = true;
                if (!has) phrases.add(d);
            }
            List<String[]> dict = removePrivate(fromJson(p.getString(K_DICT, "[]")));
            p.edit()
                    .putString(K_PHRASES, toJson(phrases))
                    .putString(K_DICT, toJson(dict))
                    .putBoolean(K_CLEANED3, true)
                    .apply();
        }
        return p;
    }

    private static List<String[]> removePrivate(List<String[]> list) {
        List<String[]> out = new ArrayList<>();
        for (String[] item : list) {
            if (!hasPrivate(item[0]) && !hasPrivate(item[1])) out.add(item);
        }
        return out;
    }

    /** 글 안에 지워야 할 낱말(2~3글자)이 있는지 지문으로 확인한다. 띄어쓰기는 무시한다. */
    static boolean hasPrivate(String text) {
        String t = text == null ? "" : text.replaceAll("\\s+", "");
        for (int len = 2; len <= 3; len++) {
            for (int i = 0; i + len <= t.length(); i++) {
                String print = fingerprint(t.substring(i, i + len));
                for (String w : PRIVATE_WORDS) if (w.equals(print)) return true;
            }
        }
        return false;
    }

    private static String fingerprint(String text) {
        try {
            byte[] d = java.security.MessageDigest.getInstance("SHA-256")
                    .digest(text.getBytes(java.nio.charset.StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder();
            for (byte b : d) sb.append(String.format("%02x", b & 0xff));
            return sb.toString();
        } catch (java.security.NoSuchAlgorithmException e) {
            return "";
        }
    }

    private static List<String[]> defaultPhrases() {
        List<String[]> phrases = new ArrayList<>();
        phrases.add(new String[]{"인사", "안녕하세요."});
        phrases.add(new String[]{"회신", "확인 후 다시 연락드리겠습니다."});
        phrases.add(new String[]{"부재", "지금은 통화가 어렵습니다. 끝나는 대로 연락드리겠습니다."});
        phrases.add(new String[]{"감사", "감사합니다."});
        phrases.add(new String[]{"마무리", "좋은 하루 보내세요."});
        return phrases;
    }

    private static List<String[]> removeOld(List<String[]> list) {
        List<String[]> out = new ArrayList<>();
        for (String[] item : list) {
            String print = fingerprint(item[0] + "\u0000" + item[1]);
            boolean same = false;
            for (String o : OLD_DEFAULTS) if (o.equals(print)) same = true;
            if (!same) out.add(item);
        }
        return out;
    }

    private static String listKey(int kind) {
        return kind == PHRASES ? K_PHRASES : kind == DICT ? K_DICT : kind == SURVEY ? "survey" : "shortcuts";
    }

    public static List<String[]> getList(Context c, int kind) {
        SharedPreferences p = sp(c);
        if (kind == SHORTCUTS && !p.contains("shortcuts")) return defaultShortcuts();
        if (kind == SURVEY && !p.contains("survey")) return defaultSurvey();
        return fromJson(p.getString(listKey(kind), "[]"));
    }

    public static void setList(Context c, int kind, List<String[]> list) {
        sp(c).edit().putString(listKey(kind), toJson(list)).apply();
    }

    /** 동의서·설문 의견란 빠른 답 기본값. */
    private static List<String[]> defaultSurvey() {
        List<String[]> list = new ArrayList<>();
        String[] xs = {"없습니다.", "특별히 없습니다.", "만족합니다.", "친절했습니다.", "감사합니다.", "설명을 잘 들었습니다.",
                "대기 시간이 길었습니다.", "불편했습니다."};
        for (String x : xs) list.add(new String[]{"", x});
        return list;
    }

    /** 텍스트 단축어 기본값: 자음 첫소리 세 개 + 띄어쓰기로 펼친다 (카톡에서 흔히 쓰는 두 글자 줄임말과 겹치지 않게). */
    private static List<String[]> defaultShortcuts() {
        List<String[]> list = new ArrayList<>();
        list.add(new String[]{"ㅇㄴㅎ", "안녕하세요."});
        list.add(new String[]{"ㄱㅅㅎ", "감사합니다."});
        list.add(new String[]{"ㅎㅇㅎ", "확인했습니다."});
        list.add(new String[]{"ㅈㅅㅎ", "죄송합니다."});
        list.add(new String[]{"ㄴㅉ", "{오늘}"});
        return list;
    }

    private static final String[] DAYS = {"일요일", "월요일", "화요일", "수요일", "목요일", "금요일", "토요일"};

    /** 문구·단축어 안의 {오늘} {어제} {내일} {요일} {시간}을 지금 날짜·시각으로 바꾼다. */
    public static String fill(String text) {
        if (text == null || text.indexOf('{') < 0) return text;
        Calendar now = Calendar.getInstance();
        String s = text.replace("{오늘}", date(now, 0)).replace("{날짜}", date(now, 0))
                .replace("{어제}", date(now, -1)).replace("{내일}", date(now, 1))
                .replace("{요일}", DAYS[now.get(Calendar.DAY_OF_WEEK) - 1])
                .replace("{시간}", String.format(java.util.Locale.KOREA, "%02d:%02d",
                        now.get(Calendar.HOUR_OF_DAY), now.get(Calendar.MINUTE)));
        return s;
    }

    private static String date(Calendar base, int addDays) {
        Calendar d = (Calendar) base.clone();
        d.add(Calendar.DAY_OF_MONTH, addDays);
        return formatDate(d.get(Calendar.YEAR), d.get(Calendar.MONTH) + 1, d.get(Calendar.DAY_OF_MONTH));
    }

    public static String formatDate(int y, int m, int d) {
        return y + ". " + m + ". " + d + ".";
    }

    /** 20240814 같은 8자리가 올바른 날짜면 '2024. 8. 14.'로, 아니면 null. */
    public static String eightDigitDate(String w) {
        if (w == null || w.length() != 8) return null;
        for (int i = 0; i < 8; i++) if (!Character.isDigit(w.charAt(i)) || w.charAt(i) > '9') return null;
        int y = Integer.parseInt(w.substring(0, 4));
        int m = Integer.parseInt(w.substring(4, 6));
        int d = Integer.parseInt(w.substring(6, 8));
        if (y < 1900 || y > 2099 || m < 1 || m > 12 || d < 1) return null;
        Calendar c = Calendar.getInstance();
        c.clear();
        c.set(y, m - 1, 1);
        if (d > c.getActualMaximum(Calendar.DAY_OF_MONTH)) return null;
        return formatDate(y, m, d);
    }

    public static boolean isDate8(Context c) { return flag(c, "date8", true); }
    public static void setDate8(Context c, boolean v) { setFlag(c, "date8", v); }

    /** 자판 글자 크기: 0 작게, 1 보통(기본), 2 크게, 3 아주 크게. */
    public static int getKeyText(Context c) { return sp(c).getInt("key_text", 1); }
    public static void setKeyText(Context c, int v) { sp(c).edit().putInt("key_text", v).apply(); }
    public static float keyTextScale(Context c) {
        if (flagOn(c, "big_mode", false)) return 1.5f;     // 큰 글씨·큰 단추 모드
        float[] s = {0.85f, 1f, 1.15f, 1.3f};
        int v = getKeyText(c);
        return s[Math.max(0, Math.min(3, v))];
    }

    /** 앱마다 마지막에 쓴 언어 (없으면 -1). */
    public static int getAppLang(Context c, String pkg) {
        if (pkg == null || pkg.isEmpty()) return -1;
        return c.getSharedPreferences("app_lang", Context.MODE_PRIVATE).getInt(pkg, -1);
    }

    public static void setAppLang(Context c, String pkg, int lang) {
        if (pkg == null || pkg.isEmpty()) return;
        c.getSharedPreferences("app_lang", Context.MODE_PRIVATE).edit().putInt(pkg, lang).apply();
    }

    /** 백업을 불러오면 올라가는 번호: 키보드가 기억하던 낱말장을 다시 읽게 한다. */
    public static int getDataVersion(Context c) { return sp(c).getInt("data_ver", 0); }

    public static boolean isContinuous(Context c) {
        return sp(c).getBoolean(K_CONTINUOUS, true);
    }

    public static void setContinuous(Context c, boolean v) {
        sp(c).edit().putBoolean(K_CONTINUOUS, v).apply();
    }

    public static boolean isPunct(Context c) {
        return sp(c).getBoolean(K_PUNCT, true);
    }

    public static void setPunct(Context c, boolean v) {
        sp(c).edit().putBoolean(K_PUNCT, v).apply();
    }

    public static boolean isAutoReturn(Context c) {
        return sp(c).getBoolean(K_AUTO_RETURN, true);
    }

    public static void setAutoReturn(Context c, boolean v) {
        sp(c).edit().putBoolean(K_AUTO_RETURN, v).apply();
    }

    public static boolean isAutoStart(Context c) {
        return sp(c).getBoolean(K_AUTO_START, true);
    }

    public static void setAutoStart(Context c, boolean v) {
        sp(c).edit().putBoolean(K_AUTO_START, v).apply();
    }

    /** 한글 자판: "cji"(천지인) 또는 "qwerty"(두벌식 쿼티). */
    public static String getKoLayout(Context c) {
        return sp(c).getString(K_KO_LAYOUT, "cji");
    }

    public static void setKoLayout(Context c, String v) {
        sp(c).edit().putString(K_KO_LAYOUT, v).apply();
    }

    /** 천지인에서 글자 뒤 띄어쓰기를 한 번에 바로 띄울지 (끄면 첫 번째는 글자 확정). */
    public static boolean isSpaceOnce(Context c) {
        return sp(c).getBoolean(K_SPACE_ONCE, false);
    }

    public static void setSpaceOnce(Context c, boolean v) {
        sp(c).edit().putBoolean(K_SPACE_ONCE, v).apply();
    }

    public static boolean isHaptic(Context c) {
        return sp(c).getBoolean(K_HAPTIC, true);
    }

    public static void setHaptic(Context c, boolean v) {
        sp(c).edit().putBoolean(K_HAPTIC, v).apply();
    }

    /** 키보드 위 줄: "phrases"(자주 쓰는 문구) 또는 "numbers"(숫자 1~0). */
    public static String getTopRow(Context c) {
        return sp(c).getString(K_TOP_ROW, "phrases");
    }

    public static void setTopRow(Context c, String v) {
        sp(c).edit().putString(K_TOP_ROW, v).apply();
    }

    /** 말이 멈춘 뒤 마이크를 끄기까지 기다리는 시간(밀리초). 0이면 끄지 않음(1분 동안 말이 없을 때만 끔). */
    public static int getSilenceMs(Context c) {
        return sp(c).getInt(K_SILENCE, 2000);
    }

    public static void setSilenceMs(Context c, int v) {
        sp(c).edit().putInt(K_SILENCE, v).apply();
    }

    // ── 입력 편의·보기 설정
    // ───────── AI 교정 (기본 꺼짐) ─────────

    public static boolean isAiOn(Context c) { return flag(c, "ai_on", false); }
    public static void setAiOn(Context c, boolean v) { setFlag(c, "ai_on", v); }

    /** 0 빠르게(Haiku), 1 정확하게(Sonnet). */
    public static int getAiModel(Context c) { return sp(c).getInt("ai_model", 0); }
    public static void setAiModel(Context c, int v) { sp(c).edit().putInt("ai_model", v).apply(); }
    public static String aiModelId(Context c) { return getAiModel(c) == 1 ? "claude-sonnet-5-5" : "claude-haiku-5-5"; }

    /** 말로 넣을 때마다 AI가 바로 처리: 0 끔, 1 다듬기, 4 영어로, 5 일본어로 (AiClient 상수). */
    public static int getAiAuto(Context c) { return sp(c).getInt("ai_auto", 0); }
    public static void setAiAuto(Context c, int v) { sp(c).edit().putInt("ai_auto", v).apply(); }

    /** API 키는 백업 파일에 들어가지 않도록 따로 둔다. */
    public static String getAiKey(Context c) {
        return c.getSharedPreferences("secret", Context.MODE_PRIVATE).getString("ai_key", "");
    }

    public static void setAiKey(Context c, String key) {
        c.getSharedPreferences("secret", Context.MODE_PRIVATE).edit().putString("ai_key", key == null ? "" : key.trim()).apply();
    }

    /** 키보드 반응 시간 기록 (최근 사용 기준 평균·최대, ms). */
    public static void saveLatency(Context c, float avg, long max, int n) {
        sp(c).edit().putFloat("lat_avg", avg).putLong("lat_max", max).putInt("lat_n", n).apply();
    }

    public static String latencyText(Context c) {
        SharedPreferences p = sp(c);
        int n = p.getInt("lat_n", 0);
        if (n == 0) return "아직 기록이 없습니다 (키보드로 글을 조금 쓴 뒤 다시 보세요)";
        return String.format(java.util.Locale.KOREA, "평균 %.1fms · 가장 느렸을 때 %dms (키 %d번 기준)",
                p.getFloat("lat_avg", 0), p.getLong("lat_max", 0), n);
    }

    public static String getText(Context c, String key) { return sp(c).getString(key, ""); }
    public static void setText(Context c, String key, String v) { sp(c).edit().putString(key, v).apply(); }

    /** 앱마다 문구를 쓴 횟수: 그 앱에서 자주 쓴 문구를 앞에 보여 준다. */
    public static int phraseUse(Context c, String pkg, String text) {
        return c.getSharedPreferences("phrase_use", Context.MODE_PRIVATE).getInt(pkg + "\t" + text, 0);
    }

    public static void addPhraseUse(Context c, String pkg, String text) {
        SharedPreferences p = c.getSharedPreferences("phrase_use", Context.MODE_PRIVATE);
        String k = pkg + "\t" + text;
        p.edit().putInt(k, p.getInt(k, 0) + 1).apply();
    }

    public static boolean flagOn(Context c, String key, boolean def) {
        return flag(c, key, def);
    }

    public static void setFlagOn(Context c, String key, boolean v) {
        setFlag(c, key, v);
    }

    private static boolean flag(Context c, String key, boolean def) {
        return sp(c).getBoolean(key, def);
    }

    private static void setFlag(Context c, String key, boolean v) {
        sp(c).edit().putBoolean(key, v).apply();
    }

    public static boolean isPreview(Context c) { return flag(c, "preview", true); }
    public static void setPreview(Context c, boolean v) { setFlag(c, "preview", v); }
    public static boolean isSound(Context c) { return flag(c, "sound", false); }
    public static void setSound(Context c, boolean v) { setFlag(c, "sound", v); }
    public static boolean isDoubleSpace(Context c) { return flag(c, "double_space", true); }
    public static void setDoubleSpace(Context c, boolean v) { setFlag(c, "double_space", v); }
    public static boolean isAutoCap(Context c) { return flag(c, "auto_cap", true); }
    public static void setAutoCap(Context c, boolean v) { setFlag(c, "auto_cap", v); }
    /** 키보드 위 줄(마이크·추천·문구 줄)을 평소에 숨길지. 기본은 숨김: 말할 때와 ☰를 열 때만 나온다. */
    public static boolean isStripHidden(Context c) { return flag(c, "strip_hide", true); }
    public static void setStripHidden(Context c, boolean v) { setFlag(c, "strip_hide", v); }

    /** 오타 자동 교정 (자주 쓴 낱말과 한 글자만 다른 처음 보는 낱말을 고친다). */
    public static boolean isAutoCorrect(Context c) { return flag(c, "autocorrect", true); }
    public static void setAutoCorrect(Context c, boolean v) { setFlag(c, "autocorrect", v); }

    /** 용어 교정 사전을 손으로 친 글에도 적용. */
    public static boolean isDictTyping(Context c) { return flag(c, "dict_typing", true); }
    public static void setDictTyping(Context c, boolean v) { setFlag(c, "dict_typing", v); }

    public static boolean isSuggest(Context c) { return flag(c, "suggest", true); }
    public static void setSuggest(Context c, boolean v) { setFlag(c, "suggest", v); }
    public static boolean isClipOn(Context c) { return flag(c, "clip_on", true); }
    public static void setClipOn(Context c, boolean v) { setFlag(c, "clip_on", v); }

    /** 진동 세기: 0 끔, 1 약하게(기본), 2 보통, 3 강하게. 예전 '진동 끔'은 0으로 이어진다. */
    public static int getHapticLevel(Context c) {
        SharedPreferences p = sp(c);
        if (p.contains("haptic_level")) return p.getInt("haptic_level", 1);
        return p.getBoolean("haptic", true) ? 1 : 0;
    }

    public static void setHapticLevel(Context c, int v) {
        sp(c).edit().putInt("haptic_level", v).putBoolean("haptic", v > 0).apply();
    }

    /** 자판이 실제로 쓰는 마이크 자리: 0 위 줄 왼쪽, 1 위 줄 오른쪽, 2 숫자키(!#1) 옆, 3 숨김(스페이스바 밀기로만). */
    public static int getMicPos(Context c) { return isMicShown(c) ? getMicPlace(c) : 3; }

    /** 설정에서 고른 마이크 자리: 0 위 줄 왼쪽(기본), 1 위 줄 오른쪽, 2 숫자키(!#1) 옆. */
    public static int getMicPlace(Context c) {
        int v = sp(c).getInt("mic_pos", 0);
        return v >= 0 && v <= 2 ? v : 0;
    }

    public static void setMicPlace(Context c, int v) { sp(c).edit().putInt("mic_pos", v).apply(); }

    /** 자판에 마이크 버튼을 보일지. 예전 '숨기기'를 골랐던 사람은 꺼진 상태로 이어진다. */
    public static boolean isMicShown(Context c) {
        SharedPreferences p = sp(c);
        if (p.contains("mic_show")) return p.getBoolean("mic_show", true);
        return p.getInt("mic_pos", 0) != 3;
    }

    public static void setMicShown(Context c, boolean v) {
        SharedPreferences.Editor e = sp(c).edit().putBoolean("mic_show", v);
        if (sp(c).getInt("mic_pos", 0) == 3) e.putInt("mic_pos", 0);
        e.apply();
    }

    /** 한 손 모드: 0 끔, 1 왼손(왼쪽으로), 2 오른손(오른쪽으로). */
    public static int getOneHand(Context c) { return sp(c).getInt("one_hand", 0); }
    public static void setOneHand(Context c, int v) { sp(c).edit().putInt("one_hand", v).apply(); }

    /** 키보드 높이: 0 낮게, 1 보통, 2 높게. */
    public static int getHeight(Context c) { return sp(c).getInt("height", 1); }
    public static void setHeight(Context c, int v) { sp(c).edit().putInt("height", v).apply(); }

    /** 테마: 0 휴대폰 설정 따라, 1 밝게, 2 어둡게. */
    public static int getTheme(Context c) { return sp(c).getInt("theme", 0); }
    public static void setTheme(Context c, int v) { sp(c).edit().putInt("theme", v).apply(); }

    public static List<String> getStrings(Context c, String key) {
        List<String> out = new ArrayList<>();
        try {
            JSONArray arr = new JSONArray(sp(c).getString(key, "[]"));
            for (int i = 0; i < arr.length(); i++) out.add(arr.optString(i, ""));
        } catch (JSONException ignored) {
        }
        return out;
    }

    public static void setStrings(Context c, String key, List<String> list) {
        JSONArray arr = new JSONArray();
        for (String x : list) arr.put(x);
        sp(c).edit().putString(key, arr.toString()).apply();
    }

    /** 마지막에 쓴 언어: 0 한국어, 1 영어. */
    public static int getLang(Context c) {
        return sp(c).getInt(K_LANG, 0);
    }

    public static void setLang(Context c, int v) {
        sp(c).edit().putInt(K_LANG, v).apply();
    }

    public static boolean isOverlayOn(Context c) {
        return sp(c).getBoolean(K_OVERLAY, true);
    }

    public static void setOverlayOn(Context c, boolean v) {
        sp(c).edit().putBoolean(K_OVERLAY, v).apply();
    }

    /** 떠 있는 마이크의 위치: 화면 오른쪽 끝에서 떨어진 거리(dp). */
    public static int getOverlayRight(Context c) {
        return sp(c).getInt(K_OVERLAY_RIGHT, 12);
    }

    public static void setOverlayRight(Context c, int dp) {
        sp(c).edit().putInt(K_OVERLAY_RIGHT, dp).apply();
    }

    /** 떠 있는 마이크의 위치: 키보드 윗변에서 위로 떨어진 거리(dp). */
    public static int getOverlayGap(Context c) {
        return sp(c).getInt(K_OVERLAY_GAP, 8);
    }

    public static void setOverlayGap(Context c, int dp) {
        sp(c).edit().putInt(K_OVERLAY_GAP, dp).apply();
    }

    public static void resetOverlayPosition(Context c) {
        sp(c).edit().remove(K_OVERLAY_RIGHT).remove(K_OVERLAY_GAP).apply();
    }

    public static String getEngine(Context c) {
        return sp(c).getString(K_ENGINE, "");
    }

    public static void setEngine(Context c, String v) {
        sp(c).edit().putString(K_ENGINE, v == null ? "" : v).apply();
    }

    /** 문구와 사전을 한 덩어리 글자로 내보낸다 (백업용). */
    public static String exportAll(Context c) {
        try {
            JSONObject o = new JSONObject();
            o.put("app", "voice-keyboard");
            o.put("phrases", new JSONArray(sp(c).getString(K_PHRASES, "[]")));
            o.put("dict", new JSONArray(sp(c).getString(K_DICT, "[]")));
            o.put("shortcuts", new JSONArray(toJson(getList(c, SHORTCUTS))));
            // 설정 전체 (클립보드 기록은 개인 정보라 빼고, 고정한 글은 넣는다)
            JSONObject settings = new JSONObject();
            for (Map.Entry<String, ?> e : sp(c).getAll().entrySet()) {
                String k = e.getKey();
                if (k.equals(K_PHRASES) || k.equals(K_DICT) || k.equals("shortcuts") || k.equals("clips")
                        || k.equals("data_ver")) continue;
                Object v = e.getValue();
                JSONObject one = new JSONObject();
                if (v instanceof Boolean) one.put("b", v);
                else if (v instanceof Integer) one.put("i", v);
                else if (v instanceof Long) one.put("l", v);
                else if (v instanceof Float) one.put("f", ((Float) v).doubleValue());
                else if (v instanceof String) one.put("s", v);
                else continue;
                settings.put(k, one);
            }
            o.put("settings", settings);
            JSONObject words = new JSONObject();
            for (Map.Entry<String, ?> e : c.getSharedPreferences("words", Context.MODE_PRIVATE).getAll().entrySet()) {
                if (e.getValue() instanceof String) words.put(e.getKey(), e.getValue());
            }
            o.put("words", words);
            JSONObject apps = new JSONObject();
            for (Map.Entry<String, ?> e : c.getSharedPreferences("app_lang", Context.MODE_PRIVATE).getAll().entrySet()) {
                if (e.getValue() instanceof Integer) apps.put(e.getKey(), e.getValue());
            }
            o.put("app_lang", apps);
            return o.toString();
        } catch (JSONException e) {
            return "";
        }
    }

    /** 백업 글자를 읽어 문구와 사전을 되돌린다. 형식이 맞지 않으면 false. */
    public static boolean importAll(Context c, String text) {
        if (text == null) return false;
        try {
            JSONObject o = new JSONObject(text.trim());
            if (!"voice-keyboard".equals(o.optString("app"))) return false;
            List<String[]> phrases = fromJson(o.getJSONArray("phrases").toString());
            List<String[]> dict = fromJson(o.getJSONArray("dict").toString());
            if ("pc".equals(o.optString("from"))) {
                // PC 프로그램에서 만든 파일: 문구·교정 사전을 지금 것에 더한다 (같은 것은 건너뜀)
                setList(c, PHRASES, merge(getList(c, PHRASES), phrases));
                setList(c, DICT, merge(getList(c, DICT), dict));
                return true;
            }
            JSONObject settings = o.optJSONObject("settings");
            if (settings != null) {
                SharedPreferences.Editor ed = sp(c).edit();
                Iterator<String> it = settings.keys();
                while (it.hasNext()) {
                    String k = it.next();
                    JSONObject one = settings.optJSONObject(k);
                    if (one == null) continue;
                    if (one.has("b")) ed.putBoolean(k, one.optBoolean("b"));
                    else if (one.has("i")) ed.putInt(k, one.optInt("i"));
                    else if (one.has("l")) ed.putLong(k, one.optLong("l"));
                    else if (one.has("f")) ed.putFloat(k, (float) one.optDouble("f"));
                    else if (one.has("s")) ed.putString(k, one.optString("s"));
                }
                ed.commit();
            }
            setList(c, PHRASES, phrases);
            setList(c, DICT, dict);
            if (o.has("shortcuts")) setList(c, SHORTCUTS, fromJson(o.getJSONArray("shortcuts").toString()));
            JSONObject words = o.optJSONObject("words");
            if (words != null) {
                SharedPreferences.Editor ed = c.getSharedPreferences("words", Context.MODE_PRIVATE).edit();
                Iterator<String> it = words.keys();
                while (it.hasNext()) {
                    String k = it.next();
                    ed.putString(k, words.optString(k));
                }
                ed.commit();
            }
            JSONObject apps = o.optJSONObject("app_lang");
            if (apps != null) {
                SharedPreferences.Editor ed = c.getSharedPreferences("app_lang", Context.MODE_PRIVATE).edit();
                Iterator<String> it = apps.keys();
                while (it.hasNext()) {
                    String k = it.next();
                    ed.putInt(k, apps.optInt(k));
                }
                ed.commit();
            }
            sp(c).edit().putInt("data_ver", getDataVersion(c) + 1).commit();
            return true;
        } catch (JSONException e) {
            return false;
        }
    }

    private static List<String[]> merge(List<String[]> have, List<String[]> more) {
        List<String[]> out = new ArrayList<>(have);
        for (String[] m : more) {
            boolean dup = false;
            for (String[] h : have) if (h[0].equals(m[0]) && h[1].equals(m[1])) { dup = true; break; }
            if (!dup) out.add(m);
        }
        return out;
    }

    private static String toJson(List<String[]> list) {
        JSONArray arr = new JSONArray();
        for (String[] pair : list) {
            JSONArray one = new JSONArray();
            one.put(pair[0] == null ? "" : pair[0]);
            one.put(pair[1] == null ? "" : pair[1]);
            arr.put(one);
        }
        return arr.toString();
    }

    private static List<String[]> fromJson(String json) {
        List<String[]> list = new ArrayList<>();
        try {
            JSONArray arr = new JSONArray(json);
            for (int i = 0; i < arr.length(); i++) {
                JSONArray one = arr.optJSONArray(i);
                if (one == null || one.length() < 2) continue;
                list.add(new String[]{one.optString(0, ""), one.optString(1, "")});
            }
        } catch (JSONException ignored) {
        }
        return list;
    }
}
