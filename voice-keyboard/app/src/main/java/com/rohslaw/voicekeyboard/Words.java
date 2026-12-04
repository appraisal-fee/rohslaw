package com.rohslaw.voicekeyboard;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * 추천 단어: 내가 친 단어를 휴대폰 안에만 기억해 두었다가, 치는 중인 단어로 시작하는 단어를 많이 쓴 순서로 보여 준다.
 * 한글은 자모 단위로 비교해 '안녀'처럼 덜 친 글자도 '안녕하세요'와 맞춘다.
 */
public final class Words {

    private static final String FILE = "words";
    private static final String KEY = "counts";
    private static final int MAX_WORDS = 3000;
    private static final int MAX_LEN = 20;

    private final SharedPreferences sp;
    private final Map<String, Integer> counts = new HashMap<>();
    private int unsaved;
    /** 저장은 화면 스레드가 아닌 뒤에서 한다 (3,000낱말을 글로 바꾸는 동안 키가 멈추지 않게). */
    private static final ExecutorService IO = Executors.newSingleThreadExecutor();
    /** 낱말마다 자모로 푼 결과를 기억해, 글자를 칠 때마다 다시 풀지 않게 한다. */
    private final java.util.HashMap<String, String> jamoCache = new java.util.HashMap<>();
    /** 내가 고쳐 친 기록: 틀린 꼴 → 고친 꼴. 다음에 같은 오타를 바로 고친다. */
    private final Map<String, String> fixes = new HashMap<>();
    /** 되돌리기로 지킨 낱말: 다시는 고치지 않는다. */
    private final java.util.Set<String> kept = new java.util.HashSet<>();

    /** 큰 한국어 사전(형태소 빈도)과 그 앞부분 목록. 없으면 기본 규칙만 쓴다. */
    private Speller speller;
    private String[] dictStems = new String[0];
    /** 앞 낱말 → 다음 낱말 횟수 ("앞\t다음"): 문맥 교정과 다음 낱말 추천에 쓴다. */
    private final Map<String, Integer> bigrams = new HashMap<>();
    /** 교정한 기록 (틀린 꼴 → 고친 꼴, 횟수): 설정의 '자주 내는 오타'. */
    private final Map<String, Integer> history = new HashMap<>();

    public Words(Context c) {
        sp = c.getSharedPreferences(FILE, Context.MODE_PRIVATE);
        try (java.io.InputStream in = c.getAssets().open("ko_morph.txt")) {
            attach(Speller.load(in));
        } catch (Exception ignored) {
        }
        try {
            JSONObject o = new JSONObject(sp.getString(KEY, "{}"));
            Iterator<String> it = o.keys();
            while (it.hasNext()) {
                String w = it.next();
                counts.put(w, o.optInt(w, 1));
            }
        } catch (JSONException ignored) {
        }
        try {
            JSONObject f = new JSONObject(sp.getString("fixes", "{}"));
            Iterator<String> it = f.keys();
            while (it.hasNext()) {
                String k = it.next();
                fixes.put(k, f.optString(k));
            }
            org.json.JSONArray k = new org.json.JSONArray(sp.getString("kept", "[]"));
            for (int i = 0; i < k.length(); i++) kept.add(k.optString(i));
            readCounts(sp.getString("bigrams", "{}"), bigrams);
            readCounts(sp.getString("history", "{}"), history);
            if (speller != null) readCounts(sp.getString("pairs", "{}"), speller.pairs);
        } catch (JSONException ignored) {
        }
        for (String w : Typos.BASE) jamoCache.put(w, jamo(w.toLowerCase()));
        // 처음 추천할 때 3,000낱말을 한꺼번에 푸느라 멈칫하지 않게, 불러올 때 미리 풀어 둔다.
        for (String w : counts.keySet()) jamoCache.put(w, jamo(w.toLowerCase()));
    }

    private static void readCounts(String json, Map<String, Integer> into) throws JSONException {
        JSONObject o = new JSONObject(json);
        Iterator<String> it = o.keys();
        while (it.hasNext()) {
            String k = it.next();
            into.put(k, o.optInt(k, 1));
        }
    }

    /** 사전을 붙이고, 기본 낱말·앞부분·끝말도 사전에 더한다. */
    void attach(Speller s) {
        for (String w : Typos.BASE) if (w.charAt(0) >= 0xAC00) s.add(w, 5f);
        for (String w : Typos.STEMS) s.add(w, 5f);
        for (String w : Typos.ENDINGS) if (!w.isEmpty() && w.charAt(0) >= 0xAC00) s.add(w, 5f);
        s.index();
        List<String> st = s.stems(4.3f);
        dictStems = st.toArray(new String[0]);
        for (String w : dictStems) jamoCache.put(w, jamo(w));
        speller = s;
    }

    /** 낱말이 틀린 꼴로 보이는지: 사전으로 나눌 수 없거나 잘 안 쓰는 글자가 섞였을 때. */
    /** 지금까지 친 자모 뒤에 이 자모가 오는 것이 얼마나 자연스러운지 (보이지 않는 키 크기 조절용). */
    float continuation(String typedJamo, char next) {
        Speller s = speller;
        return s == null ? 0f : s.continuation(typedJamo, next);
    }

    boolean looksWrong(String w) {
        if (Typos.hasRareSyllable(w)) return true;
        return speller != null && speller.hasUnknown(w);
    }

    // ───────── 문맥: 앞 낱말 → 다음 낱말 ─────────

    public synchronized void learnPair(String prev, String word) {
        if (prev == null || word == null || prev.isEmpty() || word.isEmpty()) return;
        if (prev.length() > MAX_LEN || word.length() > MAX_LEN) return;
        String k = prev + "\t" + word;
        Integer n = bigrams.get(k);
        bigrams.put(k, n == null ? 1 : n + 1);
        if (bigrams.size() > 6000) trimMap(bigrams);
    }

    synchronized int pair(String prev, String word) {
        if (prev == null || word == null) return 0;
        Integer n = bigrams.get(prev + "\t" + word);
        return n == null ? 0 : n;
    }

    /** 앞 낱말 뒤에 자주 온 낱말 (다음 낱말 추천). */
    public synchronized List<String> next(String prev, int max) {
        List<String> out = new ArrayList<>();
        if (prev == null || prev.isEmpty()) return out;
        String p = prev + "\t";
        List<Map.Entry<String, Integer>> hits = new ArrayList<>();
        for (Map.Entry<String, Integer> e : bigrams.entrySet()) {
            if (e.getKey().startsWith(p) && e.getValue() >= 2) hits.add(e);
        }
        Collections.sort(hits, new Comparator<Map.Entry<String, Integer>>() {
            @Override
            public int compare(Map.Entry<String, Integer> a, Map.Entry<String, Integer> b) {
                return b.getValue() - a.getValue();
            }
        });
        for (int i = 0; i < hits.size() && out.size() < max; i++) out.add(hits.get(i).getKey().substring(p.length()));
        return out;
    }

    private static void trimMap(Map<String, Integer> m) {
        List<Map.Entry<String, Integer>> all = new ArrayList<>(m.entrySet());
        Collections.sort(all, new Comparator<Map.Entry<String, Integer>>() {
            @Override
            public int compare(Map.Entry<String, Integer> a, Map.Entry<String, Integer> b) {
                return a.getValue() - b.getValue();
            }
        });
        for (int i = 0; i < all.size() / 5; i++) m.remove(all.get(i).getKey());
    }

    // ───────── 내 오타 습관 ─────────

    /** 고친 기록을 남기고, 바꿔 친 자모 쌍을 세어 다음부터 그 실수를 더 쉽게 고친다. */
    public synchronized void recordCorrection(String typo, String fixed) {
        if (typo == null || fixed == null || typo.equals(fixed)) return;
        String k = typo + "\t" + fixed;
        Integer n = history.get(k);
        history.put(k, n == null ? 1 : n + 1);
        if (history.size() > 300) trimMap(history);
        if (speller != null) {
            String a = jamo(typo), b = jamo(fixed);
            if (a.length() == b.length()) {
                for (int i = 0; i < a.length(); i++) {
                    if (a.charAt(i) != b.charAt(i)) {
                        String p = "" + a.charAt(i) + b.charAt(i);
                        Integer c = speller.pairs.get(p);
                        speller.pairs.put(p, c == null ? 1 : c + 1);
                    }
                }
            }
        }
        if (++unsaved >= 20) save();
    }

    /** 자주 내는 오타: "틀린 꼴 → 고친 꼴 (n번)" 목록과 헷갈리는 자모 쌍. */
    public synchronized List<String> habits(int max) {
        List<String> out = new ArrayList<>();
        List<Map.Entry<String, Integer>> all = new ArrayList<>(history.entrySet());
        Collections.sort(all, new Comparator<Map.Entry<String, Integer>>() {
            @Override
            public int compare(Map.Entry<String, Integer> a, Map.Entry<String, Integer> b) {
                return b.getValue() - a.getValue();
            }
        });
        for (int i = 0; i < all.size() && out.size() < max; i++) {
            String[] p = all.get(i).getKey().split("\t");
            if (p.length == 2) out.add(p[0] + " → " + p[1] + "  (" + all.get(i).getValue() + "번)");
        }
        if (speller != null && !speller.pairs.isEmpty()) {
            List<Map.Entry<String, Integer>> ps = new ArrayList<>(speller.pairs.entrySet());
            Collections.sort(ps, new Comparator<Map.Entry<String, Integer>>() {
                @Override
                public int compare(Map.Entry<String, Integer> a, Map.Entry<String, Integer> b) {
                    return b.getValue() - a.getValue();
                }
            });
            StringBuilder sb = new StringBuilder("헷갈리는 자모: ");
            for (int i = 0; i < ps.size() && i < 6; i++) {
                String k = ps.get(i).getKey();
                if (i > 0) sb.append(", ");
                sb.append(k.charAt(0)).append("→").append(k.charAt(1)).append(" ").append(ps.get(i).getValue()).append("번");
            }
            out.add(sb.toString());
        }
        return out;
    }

    /** 글자·숫자로만 된 낱말인지 (한글, 영문). */
    public static boolean isWordChar(char c) {
        return Character.isLetterOrDigit(c) || (c >= 0x3131 && c <= 0x318E) || (c >= 0xAC00 && c <= 0xD7A3);
    }

    /** 글 끝에서 치는 중인 낱말을 꺼낸다. */
    public static String lastWord(CharSequence before) {
        if (before == null) return "";
        int i = before.length();
        while (i > 0 && isWordChar(before.charAt(i - 1))) i--;
        return before.subSequence(i, before.length()).toString();
    }

    public synchronized void learn(String word) {
        if (word == null) return;
        word = word.trim();
        if (word.length() < 2 || word.length() > MAX_LEN) return;
        for (int i = 0; i < word.length(); i++) if (!isWordChar(word.charAt(i))) return;
        // 낱자만 있는 것(ㅋㅋ 등)과 숫자만 있는 것은 배우지 않는다.
        boolean hasSyllableOrLatin = false;
        boolean allDigits = true;
        for (int i = 0; i < word.length(); i++) {
            char c = word.charAt(i);
            if ((c >= 0xAC00 && c <= 0xD7A3) || Character.isLetter(c) && c < 0x3131) hasSyllableOrLatin = true;
            if (!Character.isDigit(c)) allDigits = false;
        }
        if (!hasSyllableOrLatin || allDigits) return;
        Integer n = counts.get(word);
        counts.put(word, n == null ? 1 : n + 1);
        if (counts.size() > MAX_WORDS) trim();
        if (++unsaved >= 20) save();
    }

    /** 문장 하나에서 낱말들을 배운다 (말로 입력한 글 등). */
    public synchronized void learnText(String text) {
        if (text == null) return;
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i <= text.length(); i++) {
            char c = i < text.length() ? text.charAt(i) : ' ';
            if (isWordChar(c)) {
                sb.append(c);
            } else if (sb.length() > 0) {
                learn(sb.toString());
                sb.setLength(0);
            }
        }
    }

    public synchronized List<String> suggest(String prefix, int max) {
        List<String> out = new ArrayList<>();
        if (prefix == null || prefix.isEmpty()) return out;
        final String p = jamo(prefix.toLowerCase());
        List<Map.Entry<String, Integer>> hits = new ArrayList<>();
        for (Map.Entry<String, Integer> e : counts.entrySet()) {
            String w = e.getKey();
            if (w.length() <= prefix.length() && w.equalsIgnoreCase(prefix)) continue;
            String jw = jamoCache.get(w);
            if (jw == null) {
                jw = jamo(w.toLowerCase());
                jamoCache.put(w, jw);
            }
            if (jw.startsWith(p)) hits.add(e);
        }
        Collections.sort(hits, new Comparator<Map.Entry<String, Integer>>() {
            @Override
            public int compare(Map.Entry<String, Integer> a, Map.Entry<String, Integer> b) {
                int c = b.getValue() - a.getValue();
                return c != 0 ? c : a.getKey().length() - b.getKey().length();
            }
        });
        for (int i = 0; i < hits.size() && out.size() < max; i++) out.add(hits.get(i).getKey());
        return out;
    }

    /** 되돌리기로 지킨 낱말은 다시 고치지 않도록 '아는 낱말'로 올린다. */
    public synchronized void accept(String word) {
        if (word == null || word.isEmpty()) return;
        Integer n = counts.get(word);
        counts.put(word, Math.max(n == null ? 0 : n, 2));
        fixes.remove(word);
        kept.add(word);
        save();
    }

    /** 방금 친 낱말을 지우고 한 글자 다르게 다시 쳤을 때, 그 고침을 기억한다. */
    public synchronized void addFix(String typo, String fixed) {
        if (typo == null || fixed == null || typo.equals(fixed) || kept.contains(typo)) return;
        if (typo.length() < 2 || typo.length() > MAX_LEN || fixed.length() > MAX_LEN) return;
        if (edit1(jamo(typo.toLowerCase()), jamo(fixed.toLowerCase())) < 0) return;
        fixes.put(typo, fixed);
        Integer n = counts.get(typo);
        // 오타로 배운 횟수는 빼서 추천·교정 후보에 오르지 않게 한다.
        if (n != null) {
            if (n <= 1) counts.remove(typo);
            else counts.put(typo, n - 1);
        }
        if (fixes.size() > 500) fixes.remove(fixes.keySet().iterator().next());
        save();
    }

    /**
     * 오타 교정 후보. 처음 보는 낱말이 자주 쓴(3번 이상) 낱말과 자모 하나만 다르면 그 낱말을 돌려준다.
     * 짧은 낱말은 다른 뜻일 때가 많아 한글은 3글자, 영어는 4글자 이상만 본다.
     * 한글에서 자모가 빠지거나 더해진 경우는 마지막 글자(조사·어미 자리)가 아닐 때만 고친다.
     */
    public String correct(String w) {
        return correct(w, null, null);
    }

    /** prev: 바로 앞 낱말(문맥), touch: 자모마다 손가락이 닿은 위치 정보. */
    public synchronized String correct(String w, String prev, Speller.Touch touch) {
        if (w == null || w.isEmpty() || w.length() > MAX_LEN || kept.contains(w)) return null;
        String mine = fixes.get(w);
        if (mine != null) return mine;
        String spelled = Typos.spell(w);
        if (spelled != null) return spelled;
        // 문법: 조사 받침 맞추기, 띄어 써야 하는 말
        String gram = Typos.particles(w, speller);
        if (gram != null) return gram;
        if (w.charAt(0) >= 0xAC00 && (speller == null || !speller.contains(w))) {
            String sp = Typos.spacing(w);
            if (sp != null) return sp;
        }
        ctxPrev = prev;
        ctxTouch = touch;
        // 문맥: 앞 낱말 뒤에 자주 쓴 말과 옆 키 하나 차이이고, 친 말은 그 자리에 써 본 적이 없으면 그 말로 (검사/감사 같은 바른 말끼리도).
        if (prev != null && pair(prev, w) == 0) {
            String jw0 = jamo(w);
            String pre = prev + "\t";
            String pick = null;
            int pickN = 2;
            for (Map.Entry<String, Integer> e : bigrams.entrySet()) {
                if (e.getValue() <= pickN || !e.getKey().startsWith(pre)) continue;
                String cand = e.getKey().substring(pre.length());
                if (cand.equals(w) || Math.abs(cand.length() - w.length()) > 1) continue;
                if (Typos.distance(jw0, jamo(cand), 0.5f, null) <= 0.5f) {
                    pick = cand;
                    pickN = e.getValue();
                }
            }
            if (pick != null) return pick;
        }
        String s = similar(w);
        if (s == null && speller != null && looksWrong(w) && w.charAt(0) >= 0xAC00) {
            // 규칙으로 못 찾았고 틀린 꼴로 보이면, 큰 사전으로 가장 그럴듯한 말을 찾는다.
            final String p = prev;
            String r = speller.correct(w, touch, p == null ? null : new Speller.Bonus() {
                @Override
                public float of(String word) {
                    int n = pair(p, word);
                    return n > 0 ? 0.7f * (float) Math.log10(1 + n) : 0f;
                }
            });
            if (r != null && !speller.hasUnknown(r)) s = r;
        }
        return s;
    }

    private String ctxPrev;
    private Speller.Touch ctxTouch;
    /** 사용자가 낱말을 눌러 직접 물어볼 때는 조금 더 너그럽게 후보를 낸다. */
    private boolean relaxed;
    private final List<Object[]> alts = new ArrayList<>();

    /** 누른 낱말에 대한 바른 말 후보 (최대 3개). 바른 말로 보이면 빈 목록. */
    public synchronized List<String> suggestFor(String w, String prev) {
        List<String> out = new ArrayList<>();
        if (w == null || w.length() < 2 || w.length() > MAX_LEN) return out;
        String first = correct(w, prev, null);
        if (first != null) out.add(first);
        relaxed = true;
        alts.clear();
        try {
            ctxPrev = prev;
            ctxTouch = null;
            similar(w);
        } finally {
            relaxed = false;
        }
        // 가까운 순, 같으면 더 자연스러운 순. 친 말이 이미 자연스러우면 훨씬 더 자연스러운 후보만.
        final boolean wrong = looksWrong(w);
        final float base = naturalness(w);
        Collections.sort(alts, new Comparator<Object[]>() {
            @Override
            public int compare(Object[] a, Object[] b) {
                int c = Float.compare((Float) a[0], (Float) b[0]);
                return c != 0 ? c : Float.compare(naturalness((String) b[1]), naturalness((String) a[1]));
            }
        });
        for (Object[] a : alts) {
            String cand = (String) a[1];
            if (out.contains(cand) || cand.equals(w)) continue;
            if (!wrong && naturalness(cand) - base < 1.5f) continue;
            out.add(cand);
            if (out.size() >= 3) break;
        }
        alts.clear();
        if (speller != null && w.charAt(0) >= 0xAC00) {
            String r = speller.correct(w, null, null);
            if (r != null && !speller.hasUnknown(r) && !out.contains(r)) out.add(r);
        }
        while (out.size() > 3) out.remove(out.size() - 1);
        return out;
    }

    private String best;
    private float bestCost;
    private int bestCount;

    /** 통째 낱말 후보 하나를 견주어, 더 가까우면(같으면 더 자주 쓴 것) 고른다. */
    private void consider(String cand, int n, String w, String jw, boolean hangul, String tail, float limit, String unused) {
        if (cand.equalsIgnoreCase(w) || Math.abs(cand.length() - w.length()) > 2) return;
        char c0 = cand.charAt(0);
        if ((c0 >= 0xAC00 && c0 <= 0xD7A3) != hangul) return;
        String jc = jamoCache.get(cand);
        if (jc == null) {
            jc = jamo(cand.toLowerCase());
            jamoCache.put(cand, jc);
        }
        if (Math.abs(jc.length() - jw.length()) > 2) return;
        // 한글에서 자모 수가 다르면 마지막 글자(조사·어미 자리)는 같아야 한다.
        if (hangul && jc.length() != jw.length() && !jc.endsWith(tail)) return;
        float c = Typos.distance(jw, jc, limit, curSub);
        if (c <= 0 || c > limit) return;
        c -= contextBonus(cand);
        if (relaxed) alts.add(new Object[]{c, cand});
        if (c < bestCost || (c == bestCost && (n > bestCount
                || (n == bestCount && best != null && naturalness(cand) > naturalness(best))))) {
            best = cand;
            bestCost = c;
            bestCount = n;
        }
    }

    private Map<Character, List<String>> stemIndex;
    private final Map<Character, List<String>> stemNear = new HashMap<>();
    private Typos.Sub curSub;

    /** 앞부분 후보: 기본 앞부분 + 큰 사전의 자주 쓰는 형태소 중, 첫 자모가 같거나 옆 키인 것만 (빠르게). */
    private List<String> stemList(String typedHeadJamo) {
        if (stemIndex == null) {
            stemIndex = new HashMap<>();
            java.util.LinkedHashSet<String> all = new java.util.LinkedHashSet<>(Typos.STEMS);
            all.addAll(Arrays.asList(dictStems));
            for (String st : all) {
                char f = jamo(st).charAt(0);
                List<String> l = stemIndex.get(f);
                if (l == null) stemIndex.put(f, l = new ArrayList<>());
                l.add(st);
            }
        }
        char f = typedHeadJamo.charAt(0);
        List<String> cached = stemNear.get(f);
        if (cached != null) return cached;
        List<String> out = new ArrayList<>();
        for (Map.Entry<Character, List<String>> e : stemIndex.entrySet()) {
            if (e.getKey() == f || Typos.subCost(f, e.getKey()) <= 0.5f) out.addAll(e.getValue());
        }
        stemNear.put(f, out);
        return out;
    }

    /**
     * 글 전체에 틀린 꼴로만 쓰이는 맞춤법·조사·띄어쓰기 규칙을 적용한다 (말로 입력한 글용).
     * 비슷한 낱말로 바꾸는 오타 교정은 하지 않는다 (음성 인식은 오타가 아니라 받아쓴 말이라서).
     */
    public String grammarText(String text) {
        if (text == null || text.isEmpty()) return text;
        StringBuilder out = new StringBuilder(text.length() + 8);
        int i = 0, n = text.length();
        while (i < n) {
            char c = text.charAt(i);
            if (!isWordChar(c)) {
                out.append(c);
                i++;
                continue;
            }
            int j = i;
            while (j < n && isWordChar(text.charAt(j))) j++;
            String w = text.substring(i, j);
            String fix = kept.contains(w) ? null : Typos.spell(w);
            if (fix == null && w.charAt(0) >= 0xAC00) {
                fix = Typos.particles(w, speller);
                if (fix == null && (speller == null || !speller.contains(w))) fix = Typos.spacing(w);
            }
            out.append(fix != null ? fix : w);
            i = j;
        }
        return out.toString();
    }

    /** 말이 얼마나 자연스러운지 (띄어쓰기는 빼고 봄). Kiwi 결과를 거를 때 쓴다. */
    public float natural(String w) {
        Speller s = speller;
        return s == null ? 0f : s.score(w.replace(" ", ""));
    }

    /** 같은 거리일 때 더 자연스러운 말을 고르는 점수. */
    private float naturalness(String w) {
        return speller == null ? 0f : speller.score(w);
    }

    /** 앞 낱말 뒤에 자주 온 말이면 조금 더 가깝게 본다. */
    private float contextBonus(String cand) {
        int n = pair(ctxPrev, cand);
        return n >= 2 ? Math.min(0.5f, 0.25f * n / 2f) : 0f;
    }

    /** 바꿔 친 값에 손가락 위치와 내 습관을 반영한다. offset은 비교하는 자모가 친 낱말에서 시작하는 자리. */
    private Typos.Sub subFor(String typedJamo, final int offset) {
        final Speller.Touch t = ctxTouch != null && ctxTouch.edge.length >= typedJamo.length() + offset ? ctxTouch : null;
        // 자주 헷갈린 자모 쌍(3번 이상)을 숫자 목록으로 (칸마다 글자열을 만들지 않게)
        long[] hk = new long[0];
        if (speller != null && !speller.pairs.isEmpty()) {
            List<Long> keys = new ArrayList<>();
            for (Map.Entry<String, Integer> e : speller.pairs.entrySet()) {
                String k = e.getKey();
                if (e.getValue() >= 3 && k.length() == 2) keys.add(((long) k.charAt(0) << 16) | k.charAt(1));
            }
            hk = new long[keys.size()];
            for (int i = 0; i < hk.length; i++) hk[i] = keys.get(i);
            Arrays.sort(hk);
        }
        final long[] habit = hk;
        return new Typos.Sub() {
            @Override
            public float cost(int i, char a, char b) {
                float c = Typos.subCost(a, b);
                if (c >= 1f && (a >= 'ㅏ') != (b >= 'ㅏ') && a >= 'ㄱ' && b >= 'ㄱ') c = 1.5f;
                if (t != null) {
                    int k = i + offset;
                    if (t.alt[k] == b) c = Math.min(c, 0.25f);
                    else if (t.edge[k] < 0.35f && c == 0.5f) c = 0.9f;
                }
                if (i == 0 && offset == 0) c += 0.15f; // 첫 자모를 잘못 치는 일은 드물다
                if (habit.length > 0 && c > 0 && Arrays.binarySearch(habit, ((long) a << 16) | b) >= 0) {
                    c = Math.max(0.2f, c - 0.25f);
                }
                return c;
            }
        };
    }

    private String similar(String w) {
        boolean hangul = true, latin = true;
        for (int i = 0; i < w.length(); i++) {
            char c = w.charAt(i);
            if (!(c >= 0xAC00 && c <= 0xD7A3)) hangul = false;
            if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z'))) latin = false;
        }
        if (hangul ? w.length() < 2 : (!latin || w.length() < 4)) return null;
        String key = latin ? w.toLowerCase() : w;
        Integer seen = counts.get(w);
        Integer seenLower = counts.get(key);
        if ((seen != null && seen >= 2) || (seenLower != null && seenLower >= 2)) return null;
        if (Typos.BASE.contains(w) || Typos.BASE.contains(key)) return null;
        // 바른 앞부분 + 바른 끝말이면 맞게 친 것이다.
        if (hangul) {
            for (int m = 1; m <= w.length(); m++) {
                String head = w.substring(0, m);
                if (Typos.ENDINGS.contains(w.substring(m)) && (Typos.STEMS.contains(head) || Typos.BASE.contains(head)
                        || (counts.containsKey(head) && counts.get(head) >= 2)
                        || (speller != null && head.length() >= 2 && speller.zipf(head) >= 3.5f))) return null;
            }
        }
        // 바른 말로 보이는 흔한 낱말(사전 형태소 둘 이하로 깔끔히 나뉨)은 더 찾지 않는다 (대부분의 낱말: 빠르게).
        if (hangul && !relaxed && speller != null && ctxTouch == null && !looksWrong(w)) {
            int pieces = speller.cleanPieces(w);
            if (pieces <= 1) return null;
            // 흔한 앞말 + 흔한 끝말(조사·어미)로 깔끔히 나뉘면 바른 말 (회의+는, 감사+합니다). 진단+셔 같은 건 더 본다.
            if (pieces == 2) {
                for (int m = 1; m < w.length(); m++) {
                    if (Typos.ENDINGS.contains(w.substring(m)) && speller.zipf(w.substring(0, m)) >= 3f) return null;
                }
            }
        }
        String jw = jamo(key);
        int L = jw.length();
        curSub = subFor(jw, 0);
        // 긴 낱말일수록 더 많이 틀려도 알아본다 (이웃 키 실수는 반만 셈).
        float limit = L < 6 ? 0.5f : L < 10 ? 1f : 2f;
        if (hangul && w.length() < 3) limit = Math.min(limit, 0.5f);
        String tail = hangul ? jamo(w.substring(w.length() - 1)) : "";
        best = null;
        bestCost = limit + 0.01f;
        bestCount = 0;
        // 1) 배운 낱말(3번 이상)과 기본 낱말장의 통째 낱말
        for (Map.Entry<String, Integer> e : counts.entrySet()) {
            if (e.getValue() >= 3) consider(e.getKey(), e.getValue(), w, jw, hangul, tail, limit, null);
        }
        for (String cand : Typos.BASE) {
            if (!counts.containsKey(cand)) consider(cand, 3, w, jw, hangul, tail, limit, null);
        }
        // 2) 앞부분 + 끝말: '괨탄은듯' → 괜찮 + 은듯
        if (hangul) {
            for (int m = 1; m <= w.length(); m++) {
                String rest = w.substring(m);
                if (!Typos.ENDINGS.contains(rest)) continue;
                String jh = jamo(w.substring(0, m));
                Typos.Sub headSub = subFor(jh, 0);
                for (String stem : stemList(jh)) {
                    if (Math.abs(stem.length() - m) > 1) continue;
                    String js = jamoCache.get(stem);
                    if (js == null) {
                        js = jamo(stem);
                        jamoCache.put(stem, js);
                    }
                    float c = Typos.distance(jh, js, limit, headSub);
                    if (c <= 0 || c > limit) continue;
                    c -= contextBonus(stem + rest);
                    if (relaxed) alts.add(new Object[]{c, stem + rest});
                    String cand = stem + rest;
                    if (c < bestCost || (c == bestCost && best != null && naturalness(cand) > naturalness(best))) {
                        best = cand;
                        bestCost = c;
                        bestCount = 2;
                    }
                }
            }
        }
        // 바른 낱말을 다른 바른 낱말로 바꾸지 않도록: 잘 안 쓰는 글자가 없으면
        // 네 글자 이상은 이웃 키 한 번 실수(0.5), 다섯 글자 이상은 한 군데 틀림(1)까지만 고친다 (멀어요→물어요 같은 오교정 방지).
        if (best != null && hangul && !relaxed && !looksWrong(w)) {
            // 두세 글자 낱말은 손가락 위치나 내 습관이 뒷받침할 때(0.25 이하)만 고친다.
            float allowed = w.length() >= 5 ? 1f : w.length() >= 4 ? 0.5f : 0.25f;
            // 옆 키 한 번 실수이고, 고친 말이 친 말보다 훨씬 자연스러우면(사전 점수 2.5 이상 차이) 짧은 낱말도 고친다
            // (그련데 → 그런데, 확일 → 확인). 바른 말끼리(검사/감사, 멀어요/물어요)는 차이가 1 남짓이라 건드리지 않는다.
            if (bestCost > allowed && bestCost <= 0.65f && speller != null
                    && naturalness(best) - naturalness(w) >= 2.5f) allowed = bestCost;
            if (bestCost > allowed) best = null;
            // 1만큼 다를 때는 자모 하나가 빠지거나 더해진 경우만 (두 군데 바꿔 친 것은 다른 낱말일 때가 많다).
            if (best != null && bestCost > 0.5f) {
                String jb = jamo(best);
                if (jb.length() == jw.length() || edit1(jw, jb) < 0) best = null;
            }
        }
        if (best != null && latin && Character.isUpperCase(w.charAt(0)) && !Character.isUpperCase(best.charAt(0))) {
            best = Character.toUpperCase(best.charAt(0)) + best.substring(1);
        }
        return best;
    }

    /** 두 글이 한 자 바꿈·빠짐·더함·자리바꿈 하나만큼 다르면 그 자리, 아니면 -1. */
    static int edit1(String a, String b) {
        int la = a.length(), lb = b.length();
        int i = 0;
        while (i < la && i < lb && a.charAt(i) == b.charAt(i)) i++;
        if (la == lb) {
            if (i == la) return -1;
            if (a.regionMatches(i + 1, b, i + 1, la - i - 1)) return i;
            if (i + 1 < la && a.charAt(i) == b.charAt(i + 1) && a.charAt(i + 1) == b.charAt(i)
                    && a.regionMatches(i + 2, b, i + 2, la - i - 2)) return i;
            return -1;
        }
        if (la + 1 == lb) return a.regionMatches(i, b, i + 1, la - i) ? i : -1;
        if (la == lb + 1) return a.regionMatches(i + 1, b, i, lb - i) ? i : -1;
        return -1;
    }

    public synchronized void forget(String word) {
        if (counts.remove(word) != null) save();
    }

    public synchronized void clear() {
        counts.clear();
        bigrams.clear();
        history.clear();
        if (speller != null) speller.pairs.clear();
        fixes.clear();
        kept.clear();
        save();
    }

    public int size() {
        return counts.size();
    }

    public synchronized void save() {
        unsaved = 0;
        final Map<String, Integer> snapshot = new HashMap<>(counts);
        final Map<String, String> fixSnap = new HashMap<>(fixes);
        final List<String> keptSnap = new ArrayList<>(kept);
        final Map<String, Integer> bigramSnap = new HashMap<>(bigrams);
        final Map<String, Integer> historySnap = new HashMap<>(history);
        final Map<String, Integer> pairSnap = speller == null ? new HashMap<String, Integer>() : new HashMap<>(speller.pairs);
        IO.execute(new Runnable() {
            @Override
            public void run() {
                sp.edit().putString(KEY, new JSONObject(snapshot).toString())
                        .putString("fixes", new JSONObject(fixSnap).toString())
                        .putString("kept", new org.json.JSONArray(keptSnap).toString())
                        .putString("bigrams", new JSONObject(bigramSnap).toString())
                        .putString("history", new JSONObject(historySnap).toString())
                        .putString("pairs", new JSONObject(pairSnap).toString())
                        .commit();
            }
        });
    }

    private void trim() {
        List<Map.Entry<String, Integer>> all = new ArrayList<>(counts.entrySet());
        Collections.sort(all, new Comparator<Map.Entry<String, Integer>>() {
            @Override
            public int compare(Map.Entry<String, Integer> a, Map.Entry<String, Integer> b) {
                return a.getValue() - b.getValue();
            }
        });
        for (int i = 0; i < all.size() / 5; i++) counts.remove(all.get(i).getKey());
    }

    private static final String CHO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ";
    private static final String[] JUNG = {"ㅏ", "ㅐ", "ㅑ", "ㅒ", "ㅓ", "ㅔ", "ㅕ", "ㅖ", "ㅗ", "ㅗㅏ", "ㅗㅐ", "ㅗㅣ", "ㅛ", "ㅜ",
            "ㅜㅓ", "ㅜㅔ", "ㅜㅣ", "ㅠ", "ㅡ", "ㅡㅣ", "ㅣ"};
    private static final String[] JONG = {"", "ㄱ", "ㄲ", "ㄱㅅ", "ㄴ", "ㄴㅈ", "ㄴㅎ", "ㄷ", "ㄹ", "ㄹㄱ", "ㄹㅁ", "ㄹㅂ", "ㄹㅅ",
            "ㄹㅌ", "ㄹㅍ", "ㄹㅎ", "ㅁ", "ㅂ", "ㅂㅅ", "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"};

    /** 한글 글자를 자모로 풀어 쓴다 ('안' → 'ㅇㅏㄴ'). 겹모음·겹받침도 나눈다. */
    public static String jamo(String s) {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c >= 0xAC00 && c <= 0xD7A3) {
                int v = c - 0xAC00;
                sb.append(CHO.charAt(v / (21 * 28)));
                sb.append(JUNG[(v / 28) % 21]);
                sb.append(JONG[v % 28]);
            } else {
                switch (c) {
                    case 'ㅘ': sb.append("ㅗㅏ"); break;
                    case 'ㅙ': sb.append("ㅗㅐ"); break;
                    case 'ㅚ': sb.append("ㅗㅣ"); break;
                    case 'ㅝ': sb.append("ㅜㅓ"); break;
                    case 'ㅞ': sb.append("ㅜㅔ"); break;
                    case 'ㅟ': sb.append("ㅜㅣ"); break;
                    case 'ㅢ': sb.append("ㅡㅣ"); break;
                    default: sb.append(c);
                }
            }
        }
        return sb.toString();
    }
}
