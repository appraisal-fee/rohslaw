package com.rohslaw.voicekeyboard;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * 한국어 오타 교정기 (잡음 통로 방식).
 * 친 낱말에서 자모를 한두 개 바꾸거나 빼거나 더한 후보를 만들고,
 * '그 말이 얼마나 자연스러운가(형태소 사전 빈도)' + '그렇게 잘못 칠 가능성(옆 키·손가락 위치·내 습관)' + '앞 낱말과의 어울림'을
 * 합쳐 가장 그럴듯한 말을 고른다. 친 그대로가 충분히 자연스러우면 고치지 않는다.
 */
final class Speller {

    /** 형태소 → log10 확률 (zipf − 9). */
    private final HashMap<String, Float> logp = new HashMap<>(40000);
    /** 사전 형태소들을 자모로 풀어 정렬한 것: 지금까지 친 자모 뒤에 어떤 글자가 오기 쉬운지 볼 때 쓴다. */
    private String[] sortedJamo = new String[0];

    private static final float UNKNOWN = -9.5f;
    private static final float PIECE = -0.3f;
    private static final float MARGIN = 1.0f;
    private static final String JAMO = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎㅏㅐㅑㅒㅓㅔㅕㅖㅗㅛㅜㅠㅡㅣ";
    private static final String DROP = "ㅎㅇㄴㄹㅁㅅㅆㄱ";

    /** 내 습관: 자주 헷갈리는 자모 쌍 ("ab" = a를 쳤는데 b였음) → 횟수. */
    final Map<String, Integer> pairs = new HashMap<>();

    static Speller load(InputStream in) throws IOException {
        Speller s = new Speller();
        BufferedReader r = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8));
        String line;
        while ((line = r.readLine()) != null) {
            if (line.isEmpty() || line.charAt(0) == '#') continue;
            int t = line.indexOf('\t');
            if (t <= 0) continue;
            s.logp.put(line.substring(0, t), Integer.parseInt(line.substring(t + 1).trim()) / 10f - 9f);
        }
        s.index();
        return s;
    }

    /** 사전에 없는 낱말을 더한다 (기본 낱말장·내가 쓴 낱말). zipf 값으로 준다. */
    void add(String w, float zipf) {
        Float old = logp.get(w);
        float v = zipf - 9f;
        if (old == null || old < v) logp.put(w, v);
    }

    void index() {
        List<String> all = new ArrayList<>(logp.size());
        for (String w : logp.keySet()) all.add(Words.jamo(w));
        String[] arr = all.toArray(new String[0]);
        Arrays.sort(arr);
        sortedJamo = arr;
    }

    /** 사전 형태소로 끝까지 나눌 수 없는 낱말인지 (모르는 글자가 끼어 있으면 오타일 가능성이 높다). */
    boolean hasUnknown(String w) {
        int n = w.length();
        boolean[] ok = new boolean[n + 1];
        ok[0] = true;
        for (int i = 1; i <= n; i++) {
            for (int j = Math.max(0, i - 10); j < i && !ok[i]; j++) {
                if (ok[j] && logp.containsKey(w.substring(j, i))) ok[i] = true;
            }
        }
        return !ok[n];
    }

    /** 자주 쓰는(zipf ≥ 3) 형태소로 나눌 때 가장 적은 조각 수 (나눌 수 없으면 99). */
    int cleanPieces(String w) {
        int n = w.length();
        int[] best = new int[n + 1];
        Arrays.fill(best, 99);
        best[0] = 0;
        for (int i = 1; i <= n; i++) {
            for (int j = Math.max(0, i - 10); j < i; j++) {
                if (best[j] >= 99) continue;
                Float p = logp.get(w.substring(j, i));
                if (p != null && p + 9f >= 3f && best[j] + 1 < best[i]) best[i] = best[j] + 1;
            }
        }
        return best[n];
    }

    /** 두 글자 이상이고 자주 쓰는(zipf ≥ min) 형태소들: 앞부분(어간) 후보로 쓴다. */
    List<String> stems(float minZipf) {
        List<String> out = new ArrayList<>();
        for (Map.Entry<String, Float> e : logp.entrySet()) {
            if (e.getKey().length() >= 2 && e.getValue() + 9f >= minZipf) out.add(e.getKey());
        }
        return out;
    }

    float zipf(String w) {
        Float p = logp.get(w);
        return p == null ? 0 : p + 9f;
    }

    boolean contains(String w) {
        return logp.containsKey(w);
    }

    /** 자모 앞부분으로 시작하는 사전 형태소 수. */
    int prefixCount(String p) {
        int lo = lower(p);
        int hi = lower(p + '￿');
        return hi - lo;
    }

    private int lower(String p) {
        int lo = 0, hi = sortedJamo.length;
        while (lo < hi) {
            int mid = (lo + hi) >>> 1;
            if (sortedJamo[mid].compareTo(p) < 0) lo = mid + 1;
            else hi = mid;
        }
        return lo;
    }

    /**
     * 지금까지 친 자모 뒤에 이 자모가 오는 것이 얼마나 자연스러운지 (클수록 자연스러움).
     * 낱말 끝 2~6자모가 사전 형태소의 앞부분과 맞는 수를 본다.
     */
    float continuation(String typedJamo, char next) {
        String x = typedJamo + next;
        float best = 0;
        for (int n = 2; n <= 6 && n <= x.length(); n++) {
            int c = prefixCount(x.substring(x.length() - n));
            if (c > 0) best = Math.max(best, n + (float) Math.log10(1 + c));
        }
        return best;
    }

    /** 낱말이 얼마나 자연스러운지: 형태소로 나누는 가장 좋은 방법의 log10 확률 합. */
    float score(String w) {
        int n = w.length();
        float[] best = new float[n + 1];
        Arrays.fill(best, -1e9f);
        best[0] = 0;
        for (int i = 1; i <= n; i++) {
            for (int j = Math.max(0, i - 10); j < i; j++) {
                if (best[j] <= -1e8f) continue;
                Float p = logp.get(w.substring(j, i));
                float v;
                if (p != null) v = best[j] + p + PIECE;
                else if (i - j == 1) v = best[j] + UNKNOWN;
                else continue;
                if (v > best[i]) best[i] = v;
            }
        }
        return best[n];
    }

    /** 손가락 위치 정보: 자모마다 키 가장자리에 얼마나 가까웠는지(0 가운데~1 가장자리)와 가장 가까운 다른 키. */
    static final class Touch {
        final float[] edge;
        final char[] alt;

        Touch(float[] edge, char[] alt) {
            this.edge = edge;
            this.alt = alt;
        }
    }

    private static final class Cand {
        final String jamo;
        final float cost;
        final int edits;

        Cand(String jamo, float cost, int edits) {
            this.jamo = jamo;
            this.cost = cost;
            this.edits = edits;
        }
    }

    /** 한 자모를 다른 자모로 잘못 쳤을 가능성 (log10). */
    private float subCost(char typed, char want, int pos, Touch t) {
        boolean vowelA = typed >= 'ㅏ', vowelB = want >= 'ㅏ';
        if (vowelA != vowelB) return 99;
        float base = Typos.subCost(typed, want) <= 0.5f ? -2.0f : -3.6f;
        if (t != null && pos < t.edge.length) {
            if (t.alt[pos] == want) base = Math.max(base, -0.8f - (1 - t.edge[pos]));
            else if (t.edge[pos] < 0.35f && base > -3f) base = -3.2f;
        }
        Integer n = pairs.get("" + typed + want);
        if (n != null && n >= 3) base += Math.min(1.2f, 0.4f * (float) Math.log(n));
        return base;
    }

    /** 고칠 말을 돌려준다. 친 그대로가 낫거나 고칠 수 없으면 null. bonus는 앞 낱말과의 어울림 점수. */
    String correct(String word, Touch touch, Bonus bonus) {
        if (word.length() < 2 || word.length() > 10) return null;
        for (int i = 0; i < word.length(); i++) {
            char c = word.charAt(i);
            if (c < 0xAC00 || c > 0xD7A3) return null;
        }
        String jw = Words.jamo(word);
        if (touch != null && touch.edge.length != jw.length()) touch = null;
        float base = score(word) + (bonus == null ? 0 : bonus.of(word));
        HashMap<String, Float> seen = new HashMap<>();
        List<Cand> level1 = new ArrayList<>();
        edits(jw, 0, 0, touch, level1, true);
        List<Cand> all = new ArrayList<>(level1);
        for (Cand c : level1) {
            if (c.cost < -3.1f) continue;
            edits(c.jamo, c.cost, 1, null, all, false);
        }
        String best = null;
        float bestTotal = base + MARGIN;
        for (Cand c : all) {
            String w = compose(c.jamo);
            if (w == null || w.equals(word)) continue;
            Float sc = seen.get(w);
            if (sc == null) {
                sc = score(w) + (bonus == null ? 0 : bonus.of(w));
                seen.put(w, sc);
            }
            float total = sc + c.cost;
            if (total > bestTotal) {
                bestTotal = total;
                best = w;
            }
        }
        return best;
    }

    interface Bonus {
        float of(String word);
    }

    private void edits(String j, float cost, int edits, Touch t, List<Cand> out, boolean full) {
        int n = j.length();
        for (int i = 0; i < n; i++) {
            char a = j.charAt(i);
            // 바꿔 침
            for (int k = 0; k < JAMO.length(); k++) {
                char b = JAMO.charAt(k);
                if (b == a) continue;
                float c = subCost(a, b, i, t);
                if (c > 50 || (!full && c < -2.2f)) continue;
                out.add(new Cand(j.substring(0, i) + b + j.substring(i + 1), cost + c, edits + 1));
            }
            // 더 침 (같은 키 두 번은 흔함)
            float del = i > 0 && j.charAt(i - 1) == a ? -2.0f : -3.0f;
            out.add(new Cand(j.substring(0, i) + j.substring(i + 1), cost + del, edits + 1));
            // 자리 바꿈
            if (full && i + 1 < n && j.charAt(i + 1) != a) {
                out.add(new Cand(j.substring(0, i) + j.charAt(i + 1) + a + j.substring(i + 2), cost - 3.0f, edits + 1));
            }
        }
        // 빠뜨림
        String ins = full ? JAMO : DROP;
        for (int i = 0; i <= n; i++) {
            for (int k = 0; k < ins.length(); k++) {
                out.add(new Cand(j.substring(0, i) + ins.charAt(k) + j.substring(i), cost - 3.0f, edits + 1));
            }
        }
    }

    /** 자모 줄을 글자로 모은다. 홀로 남는 자모가 있으면 null. */
    static String compose(String jamo) {
        List<Character> list = new ArrayList<>(jamo.length());
        for (int i = 0; i < jamo.length(); i++) list.add(jamo.charAt(i));
        String s = Hangul.text(Hangul.compose(list));
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c < 0xAC00 || c > 0xD7A3) return null;
        }
        return s;
    }
}
