package com.rohslaw.voicekeyboard;

import java.util.ArrayList;
import java.util.List;

import kr.pe.bab2min.Kiwi;
import kr.pe.bab2min.KiwiBuilder;

/**
 * Kiwi(한국어 형태소 분석기, Apache 2.0)로 오타를 찾는다. 안드로이드와 상관없는 부분만 모아 둔 것.
 * Kiwi가 오타로 보고 고친 형태소가 들어 있는 어절을 찾아, 고친 형태소를 다시 이어 붙인 말을 돌려준다.
 */
final class KiwiFix implements AutoCloseable {

    /** 고칠 자리: 원문에서 [start, end) 를 fixed 로. cost는 Kiwi가 매긴 오타 비용. */
    static final class Edit {
        final int start, end;
        final String original, fixed;
        final float cost;

        Edit(int start, int end, String original, String fixed, float cost) {
            this.start = start;
            this.end = end;
            this.original = original;
            this.fixed = fixed;
            this.cost = cost;
        }
    }

    private final Kiwi kiwi;
    private final KiwiBuilder.PreparedTypoTransformer typo;
    private final Kiwi.AnalyzeOption option;

    KiwiFix(String modelDir) throws Exception {
        try (KiwiBuilder b = new KiwiBuilder(modelDir, 1, KiwiBuilder.BuildOption.default_)) {
            kiwi = b.build();
        }
        // 기본 오타 묶음 + 자모 하나 차이(옆 키 실수 등). 비용 1.5 이하의 그럴듯한 고침만 받는다.
        typo = KiwiBuilder.basicTypoSet.copy().setFuzzyTypoCost(1.5f, true, 2).prepare();
        option = new Kiwi.AnalyzeOption(Kiwi.Match.allWithNormalizing, null, Kiwi.Dialect.standard, 3.0f, typo, 10f);
    }

    /** 글에서 고칠 자리들을 찾는다. */
    List<Edit> check(String text) {
        List<Edit> out = new ArrayList<>();
        if (text == null || text.trim().isEmpty()) return out;
        Kiwi.TokenResult[] rs = kiwi.analyze(text, 1, option);
        if (rs == null || rs.length == 0 || rs[0].tokens == null) return out;
        Kiwi.Token[] ts = rs[0].tokens;
        int i = 0;
        while (i < ts.length) {
            int j = i;
            // 같은 어절(띄어쓰기 단위)에 속한 형태소들을 모은다.
            while (j < ts.length && ts[j].wordPosition == ts[i].wordPosition && ts[j].sentPosition == ts[i].sentPosition) j++;
            float cost = 0;
            for (int k = i; k < j; k++) cost = Math.max(cost, ts[k].typoCost);
            if (cost > 0) {
                int start = Integer.MAX_VALUE, end = 0;
                for (int k = i; k < j; k++) {
                    start = Math.min(start, ts[k].position);
                    end = Math.max(end, ts[k].position + ts[k].length);
                }
                // 어절 앞뒤 문장부호는 빼고, 글자 부분만 바꾼다.
                Kiwi.JoinableToken[] jt = new Kiwi.JoinableToken[j - i];
                for (int k = i; k < j; k++) jt[k - i] = new Kiwi.JoinableToken(ts[k].form, ts[k].tag);
                String fixed;
                try {
                    fixed = kiwi.join(jt);
                } catch (RuntimeException e) {
                    fixed = null;
                }
                if (fixed != null && start < end && end <= text.length()) {
                    String orig = text.substring(start, end);
                    fixed = fixed.trim();
                    if (!fixed.isEmpty() && !fixed.equals(orig)) out.add(new Edit(start, end, orig, fixed, cost));
                }
            }
            i = j;
        }
        return out;
    }

    @Override
    public void close() throws Exception {
        typo.close();
        kiwi.close();
    }
}
