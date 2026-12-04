package com.rohslaw.voicekeyboard;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

/** 문구·교정 사전·옵션을 휴대폰 안에만 저장한다. */
public final class Store {

    public static final int PHRASES = 0;
    public static final int DICT = 1;

    private static final String FILE = "store";
    private static final String K_PHRASES = "phrases";
    private static final String K_DICT = "dict";
    private static final String K_CONTINUOUS = "continuous";
    private static final String K_PUNCT = "punct";
    private static final String K_ENGINE = "engine";
    private static final String K_AUTO_RETURN = "auto_return";
    private static final String K_AUTO_START = "auto_start";
    private static final String K_READY = "ready";

    private Store() {}

    private static SharedPreferences sp(Context c) {
        SharedPreferences p = c.getSharedPreferences(FILE, Context.MODE_PRIVATE);
        if (!p.getBoolean(K_READY, false)) {
            List<String[]> phrases = new ArrayList<>();
            phrases.add(new String[]{"병원명", "가톨릭대학교 부천성모병원"});
            phrases.add(new String[]{"부서", "원무팀 법무Unit"});
            phrases.add(new String[]{"인사", "안녕하세요. 가톨릭대학교 부천성모병원 원무팀 법무Unit입니다."});
            phrases.add(new String[]{"회신", "확인 후 다시 연락드리겠습니다."});
            phrases.add(new String[]{"감사", "감사합니다."});
            List<String[]> dict = new ArrayList<>();
            dict.add(new String[]{"부천 성모 병원", "부천성모병원"});
            dict.add(new String[]{"법무 유닛", "법무Unit"});
            dict.add(new String[]{"원무 팀", "원무팀"});
            p.edit()
                    .putString(K_PHRASES, toJson(phrases))
                    .putString(K_DICT, toJson(dict))
                    .putBoolean(K_CONTINUOUS, true)
                    .putBoolean(K_PUNCT, true)
                    .putBoolean(K_READY, true)
                    .apply();
        }
        return p;
    }

    public static List<String[]> getList(Context c, int kind) {
        return fromJson(sp(c).getString(kind == PHRASES ? K_PHRASES : K_DICT, "[]"));
    }

    public static void setList(Context c, int kind, List<String[]> list) {
        sp(c).edit().putString(kind == PHRASES ? K_PHRASES : K_DICT, toJson(list)).apply();
    }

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
            setList(c, PHRASES, phrases);
            setList(c, DICT, dict);
            return true;
        } catch (JSONException e) {
            return false;
        }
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
