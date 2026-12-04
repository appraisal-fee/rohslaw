package com.rohslaw.voicekeyboard;

import android.content.Context;
import android.graphics.Canvas;
import android.os.Build;
import android.os.SystemClock;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.os.Handler;
import android.os.Looper;
import android.util.SparseArray;
import android.util.TypedValue;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;

import java.util.ArrayList;
import java.util.List;

/**
 * 자판 전체를 한 화면에 직접 그린다. 키마다 화면 부품을 따로 만들지 않아 가볍고,
 * 여러 손가락을 동시에 받아 빠르게 칠 때도 놓치지 않는다. 키 사이 빈틈 없이 가장 가까운 키로 받는다.
 * 누른 글자는 손가락 위로 크게 보여 주고(미리보기), 길게 누르면 구석에 적힌 숫자·기호를 넣는다.
 */
public class KeyboardView extends View {

    /** 키 하나. */
    public static final class Key {
        public String label;
        /** 그릴 때마다 줄을 나누지 않도록 기억해 둔 값. */
        private String linesOf;
        private String[] lines;
        public final String action;
        final float weight;
        final boolean func;
        final boolean spacer;
        public boolean accent;
        public float textSp;
        /** 키 오른쪽 위에 작게 적는 글자. 길게 누르면 이 글자가 들어간다. */
        public String hint;
        /** 미리보기 풍선을 띄울 키인지. */
        public boolean preview;
        final RectF rect = new RectF();
        boolean pressed;
        /** 손을 뗀 때. 눌림 색을 부드럽게 되돌리는 데 쓴다. */
        long releasedAt;

        Key(String label, String action, float weight, boolean func, boolean spacer) {
            this.label = label;
            this.action = action;
            this.weight = weight;
            this.func = func;
            this.spacer = spacer;
        }
    }

    /** 자판 한 줄. */
    public static final class Row {
        final List<Key> keys = new ArrayList<>();

        public Key add(String label, String action, float weight, boolean func) {
            Key k = new Key(label, action, weight, func, false);
            keys.add(k);
            return k;
        }

        public void space(float weight) {
            keys.add(new Key("", "", weight, false, true));
        }
    }

    /** 키 눌림을 받는 쪽. */
    public interface Listener {
        void onPress(Key key);

        void onDrag(Key key, float dx);

        /** 길게 눌렀을 때. 처리했으면 true(그러면 뗄 때 아무 일도 하지 않는다). */
        boolean onLongPress(Key key);

        /** 두 키 경계 가까이 눌렀을 때 어느 키로 볼지 (다음에 올 글자를 짐작해 고른다). */
        Key prefer(Key hit, Key other, float edge);

        void onRelease(Key key, float dx, boolean cancelled);
    }

    private final class Pointer {
        Key key;
        float x, y;
        boolean moved;
        boolean longDone;
        Runnable longTask;
    }

    private static final long LONG_PRESS_MS = 380;
    private static final long FADE_MS = 50;

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final List<Row> rows = new ArrayList<>();
    private final SparseArray<Pointer> pointers = new SparseArray<>();
    private final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint text = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint shadow = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final float inset;
    private final float radius;
    private final int slop;
    private final int cKey, cFunc, cPressed, cText, cSub, cAccent;
    private Listener listener;
    private boolean previewOn = true;
    private Key previewKey;

    public KeyboardView(Context context) {
        super(context);
        float density = context.getResources().getDisplayMetrics().density;
        inset = 3 * density;
        radius = 9 * density;
        slop = ViewConfiguration.get(context).getScaledTouchSlop();
        cKey = context.getColor(R.color.kb_key);
        cFunc = context.getColor(R.color.kb_key_func);
        cPressed = context.getColor(R.color.kb_key_pressed);
        cText = context.getColor(R.color.kb_text);
        cSub = context.getColor(R.color.kb_text_sub);
        cAccent = context.getColor(R.color.kb_accent);
        text.setTextAlign(Paint.Align.CENTER);
        text.setTypeface(Typeface.create(Typeface.DEFAULT, Typeface.NORMAL));
        shadow.setColor(0x33000000);
    }

    public void setListener(Listener listener) {
        this.listener = listener;
    }

    private float textScale = 1f;

    /** 자판 글자 크기 배율 (설정 > 보기 > 자판 글자 크기). */
    public void setTextScale(float s) {
        if (s != textScale) {
            textScale = s;
            invalidate();
        }
    }

    public void setPreviewOn(boolean on) {
        previewOn = on;
    }

    public Row newRow() {
        Row r = new Row();
        rows.add(r);
        return r;
    }

    public int rowCount() {
        return rows.size();
    }

    /** 새 자판을 그리기 전에 비운다. 누르고 있던 키는 그대로 놓아준다. */
    public void clearRows() {
        for (int i = 0; i < pointers.size(); i++) {
            Pointer p = pointers.valueAt(i);
            if (p.longTask != null) handler.removeCallbacks(p.longTask);
        }
        rows.clear();
        pointers.clear();
        previewKey = null;
    }

    public void refresh() {
        layoutKeys(getWidth(), getHeight());
        invalidate();
    }

    @Override
    protected void onSizeChanged(int w, int h, int oldw, int oldh) {
        super.onSizeChanged(w, h, oldw, oldh);
        layoutKeys(w, h);
    }

    private void layoutKeys(int w, int h) {
        if (rows.isEmpty() || w == 0 || h == 0) return;
        float rowH = (float) h / rows.size();
        for (int i = 0; i < rows.size(); i++) {
            Row r = rows.get(i);
            float total = 0;
            for (Key k : r.keys) total += k.weight;
            float x = 0;
            for (Key k : r.keys) {
                float kw = w * k.weight / total;
                k.rect.set(x, i * rowH, x + kw, (i + 1) * rowH);
                x += kw;
            }
        }
    }

    // ───────────────────────── 그리기 ─────────────────────────

    @Override
    protected void onDraw(Canvas canvas) {
        // 빠르게: 키 전체 그림은 한 번 기록해 두고(글자·배치가 바뀔 때만 다시), 누를 때는 누른 키만 덧그린다.
        if (Build.VERSION.SDK_INT >= 29 && canvas.isHardwareAccelerated()) {
            int sig = signature();
            if (baseNode == null || sig != baseSig || !baseNode.hasDisplayList()) {
                if (baseNode == null) baseNode = new android.graphics.RenderNode("keys");
                baseNode.setPosition(0, 0, getWidth(), getHeight());
                Canvas rc = baseNode.beginRecording();
                drawKeys(rc, false);
                baseNode.endRecording();
                baseSig = sig;
            }
            canvas.drawRenderNode(baseNode);
            for (Row r : rows) {
                for (Key k : r.keys) {
                    if (k.spacer || (!k.pressed && k.releasedAt == 0)) continue;
                    drawKey(canvas, k, keyColor(k));
                }
            }
        } else {
            drawKeys(canvas, true);
        }
        if (previewOn && previewKey != null && previewKey.pressed) drawPreview(canvas, previewKey);
    }

    private android.graphics.RenderNode baseNode;
    private int baseSig;

    private void drawKeys(Canvas canvas, boolean dynamic) {
        for (Row r : rows) {
            for (Key k : r.keys) {
                if (k.spacer) continue;
                drawKey(canvas, k, dynamic ? keyColor(k) : (k.func ? cFunc : cKey));
            }
        }
    }

    private void drawKey(Canvas canvas, Key k, int color) {
        fill.setColor(color);
        canvas.drawRoundRect(k.rect.left + inset, k.rect.top + inset,
                k.rect.right - inset, k.rect.bottom - inset, radius, radius, fill);
        drawLabel(canvas, k, k.rect, 1f);
        if (k.hint != null) drawHint(canvas, k);
    }

    /** 키 그림이 바뀌었는지 알아보는 값 (글자·위치·색·크기). */
    private int signature() {
        int h = getWidth() * 31 + getHeight();
        h = h * 31 + Float.floatToIntBits(textScale);
        h = h * 31 + cKey + cFunc * 7;
        for (Row r : rows) {
            for (Key k : r.keys) {
                h = h * 31 + (k.label == null ? 0 : k.label.hashCode());
                h = h * 31 + (k.hint == null ? 0 : k.hint.hashCode());
                h = h * 31 + (k.accent ? 1 : 0) + (k.func ? 2 : 0) + (k.spacer ? 4 : 0);
                h = h * 31 + Float.floatToIntBits(k.textSp);
                h = h * 31 + Float.floatToIntBits(k.rect.left) + Float.floatToIntBits(k.rect.top) * 3
                        + Float.floatToIntBits(k.rect.right) * 7;
            }
        }
        return h;
    }

    /** 누른 키는 바로 어두워지고, 손을 떼면 짧게 서서히 원래 색으로 돌아간다 (딱딱하지 않게). */
    private int keyColor(Key k) {
        int base = k.func ? cFunc : cKey;
        if (k.pressed) return cPressed;
        if (k.releasedAt == 0) return base;
        float t = (SystemClock.uptimeMillis() - k.releasedAt) / (float) FADE_MS;
        if (t >= 1f) {
            k.releasedAt = 0;
            return base;
        }
        postInvalidateOnAnimation();
        return blend(cPressed, base, t);
    }

    private static int blend(int from, int to, float t) {
        int a = (int) (((from >>> 24) & 0xff) * (1 - t) + ((to >>> 24) & 0xff) * t);
        int r = (int) (((from >> 16) & 0xff) * (1 - t) + ((to >> 16) & 0xff) * t);
        int g = (int) (((from >> 8) & 0xff) * (1 - t) + ((to >> 8) & 0xff) * t);
        int b = (int) ((from & 0xff) * (1 - t) + (to & 0xff) * t);
        return (a << 24) | (r << 16) | (g << 8) | b;
    }

    private float spScale = -1;
    private final RectF previewBox = new RectF();

    private float sp(float v) {
        if (spScale < 0) spScale = TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, 1, getResources().getDisplayMetrics());
        return v * spScale;
    }

    private static String[] linesOf(Key k) {
        if (k.lines == null || k.linesOf != k.label) {
            k.linesOf = k.label;
            k.lines = k.label.indexOf('\n') < 0 ? new String[] {k.label} : k.label.split("\n");
        }
        return k.lines;
    }

    private void drawLabel(Canvas canvas, Key k, RectF box, float scale) {
        float size = k.textSp > 0 ? k.textSp : (k.func ? 15 : (k.label.length() > 1 ? 19 : 22));
        text.setTextSize(sp(size) * scale * textScale);
        text.setColor(k.accent ? cAccent : ("space".equals(k.action) ? cSub : cText));
        String[] lines = linesOf(k);
        float lineH = text.getFontSpacing();
        float cy = box.centerY() - (lines.length - 1) * lineH / 2f;
        float maxW = box.width() - inset * 4;
        for (int i = 0; i < lines.length; i++) {
            String line = lines[i];
            float tw = text.measureText(line);
            float keep = text.getTextSize();
            if (tw > maxW && tw > 0) text.setTextSize(keep * maxW / tw);
            canvas.drawText(line, box.centerX(), cy + i * lineH - (text.ascent() + text.descent()) / 2f, text);
            text.setTextSize(keep);
        }
    }

    private void drawHint(Canvas canvas, Key k) {
        text.setTextSize(sp(10));
        text.setColor(cSub);
        float x = k.rect.right - inset - sp(7);
        float y = k.rect.top + inset + sp(12);
        canvas.drawText(k.hint, x, y, text);
    }

    /** 누른 글자를 손가락 위로 크게 보여 준다 (위 줄과 겹쳐도 보이도록 바깥에 그린다). */
    private void drawPreview(Canvas canvas, Key k) {
        float w = Math.max(k.rect.width() * 1.25f, sp(46));
        float h = k.rect.height() * 1.15f;
        float cx = k.rect.centerX();
        cx = Math.max(w / 2f, Math.min(cx, getWidth() - w / 2f));
        RectF box = previewBox;
        box.set(cx - w / 2f, k.rect.top - h + inset * 2, cx + w / 2f, k.rect.top + inset * 2);
        canvas.drawRoundRect(box.left, box.top + inset, box.right, box.bottom + inset, radius, radius, shadow);
        fill.setColor(cKey);
        canvas.drawRoundRect(box, radius, radius, fill);
        boolean accent = k.accent;
        k.accent = false;
        drawLabel(canvas, k, box, 1.35f);
        k.accent = accent;
    }

    // ───────────────────────── 터치 ─────────────────────────

    /** 닿은 자리에서 가장 가까운 키를 찾는다 (키 사이 틈에 닿아도 놓치지 않게). */
    // ───────── 내 손버릇 맞춤: 키마다 늘 누르던 자리(가운데에서 얼마나 비껴 누르는지)를 배워 판정에 반영 ─────────

    /** 키 동작 → {가로 치우침, 세로 치우침 (키 크기 대비), 횟수}. */
    private final java.util.HashMap<String, float[]> bias = new java.util.HashMap<>();
    public boolean biasOn = true;
    private String pendAction;
    private float pendDx, pendDy;
    private static final int BIAS_MIN = 15;

    private static boolean learnable(String a) {
        return a != null && (a.startsWith("k:") || a.startsWith("e:") || a.startsWith("cji:") || a.startsWith("st:")
                || (a.startsWith("t:") && a.length() == 3));
    }

    /** 누른 자리를 기록한다. 바로 다음에 ⌫가 오면 오타였던 것이라 버린다. */
    private void learnTouch(Key k, float x, float y) {
        if ("del".equals(k.action)) {
            pendAction = null;
            return;
        }
        if (pendAction != null) {
            float[] b = bias.get(pendAction);
            if (b == null) bias.put(pendAction, b = new float[3]);
            float a = b[2] < 20 ? 1f / (b[2] + 1) : 0.05f;
            b[0] += (pendDx - b[0]) * a;
            b[1] += (pendDy - b[1]) * a;
            b[2] = Math.min(b[2] + 1, 10000);
            pendAction = null;
        }
        if (!learnable(k.action)) return;
        pendAction = k.action;
        pendDx = (x - k.rect.centerX()) / Math.max(1f, k.rect.width());
        pendDy = (y - k.rect.centerY()) / Math.max(1f, k.rect.height());
    }

    /** 손버릇을 반영한 판정: 주변 키들 가운데, 그 키를 늘 누르던 자리에 가장 가까운 키. */
    private Key biasedKeyAt(float x, float y, Key raw) {
        if (!biasOn || bias.isEmpty() || raw == null || !learnable(raw.action)) return raw;
        Key best = raw;
        float bestScore = score(raw, x, y);
        for (Row r : rows) {
            for (Key k : r.keys) {
                if (k == raw || k.spacer || !learnable(k.action)) continue;
                float w = k.rect.width(), h = k.rect.height();
                if (x < k.rect.left - w * 0.4f || x > k.rect.right + w * 0.4f
                        || y < k.rect.top - h * 0.4f || y > k.rect.bottom + h * 0.4f) continue;
                float s = score(k, x, y);
                if (s < bestScore) {
                    bestScore = s;
                    best = k;
                }
            }
        }
        return best;
    }

    private float score(Key k, float x, float y) {
        float dx = 0, dy = 0;
        float[] b = bias.get(k.action);
        if (b != null && b[2] >= BIAS_MIN) {
            dx = Math.max(-0.3f, Math.min(0.3f, b[0]));
            dy = Math.max(-0.3f, Math.min(0.3f, b[1]));
        }
        float ex = (x - (k.rect.centerX() + dx * k.rect.width())) / Math.max(1f, k.rect.width() / 2f);
        float ey = (y - (k.rect.centerY() + dy * k.rect.height())) / Math.max(1f, k.rect.height() / 2f);
        return ex * ex + ey * ey;
    }

    public String exportBias() {
        StringBuilder sb = new StringBuilder();
        for (java.util.Map.Entry<String, float[]> e : bias.entrySet()) {
            float[] b = e.getValue();
            sb.append(e.getKey()).append('\t').append(b[0]).append('\t').append(b[1]).append('\t').append(b[2]).append('\n');
        }
        return sb.toString();
    }

    public void importBias(String s) {
        bias.clear();
        if (s == null) return;
        for (String line : s.split("\n")) {
            String[] p = line.split("\t");
            if (p.length != 4) continue;
            try {
                bias.put(p[0], new float[]{Float.parseFloat(p[1]), Float.parseFloat(p[2]), Float.parseFloat(p[3])});
            } catch (NumberFormatException ignored) {
            }
        }
    }

    private Key keyAt(float x, float y) {
        return biasedKeyAt(x, y, rawKeyAt(x, y));
    }

    private Key rawKeyAt(float x, float y) {
        if (rows.isEmpty()) return null;
        Row row = null;
        for (Row r : rows) {
            if (r.keys.isEmpty()) continue;
            RectF any = r.keys.get(0).rect;
            if (y >= any.top && y < any.bottom) row = r;
        }
        if (row == null) row = y < 0 ? rows.get(0) : rows.get(rows.size() - 1);
        Key best = null;
        float bestDist = Float.MAX_VALUE;
        for (Key k : row.keys) {
            if (k.spacer) continue;
            if (x >= k.rect.left && x < k.rect.right) return k;
            float d = Math.min(Math.abs(x - k.rect.left), Math.abs(x - k.rect.right));
            if (d < bestDist) {
                bestDist = d;
                best = k;
            }
        }
        return best;
    }

    @Override
    public boolean onTouchEvent(MotionEvent e) {
        int action = e.getActionMasked();
        switch (action) {
            case MotionEvent.ACTION_DOWN:
            case MotionEvent.ACTION_POINTER_DOWN: {
                int idx = e.getActionIndex();
                final int id = e.getPointerId(idx);
                if (Build.VERSION.SDK_INT >= 30) requestUnbufferedDispatch(e);
                Key k = keyAt(e.getX(idx), e.getY(idx));
                if (k == null) return true;
                measureTouch(k, e.getX(idx), e.getY(idx));
                if (listener != null && touchAlt != null && touchEdge >= 0.55f) {
                    Key pick = listener.prefer(k, touchAlt, touchEdge);
                    if (pick != null && pick != k) {
                        touchAlt = k;
                        touchEdge = 1f - touchEdge * 0.5f;
                        k = pick;
                    }
                }
                learnTouch(k, e.getX(idx), e.getY(idx));
                // 앞서 누르던 손가락이 있으면(빠르게 이어 칠 때) 그 키를 먼저 끝낸다.
                if (action == MotionEvent.ACTION_POINTER_DOWN) releaseAllExcept(id, e);
                final Pointer p = new Pointer();
                p.key = k;
                p.x = e.getX(idx);
                p.y = e.getY(idx);
                p.longTask = new Runnable() {
                    @Override
                    public void run() {
                        if (pointers.get(id) != p || p.moved || listener == null) return;
                        if (listener.onLongPress(p.key)) {
                            p.longDone = true;
                            previewKey = null;
                            invalidate();
                        }
                    }
                };
                handler.postDelayed(p.longTask, LONG_PRESS_MS);
                pointers.put(id, p);
                k.pressed = true;
                previewKey = k.preview ? k : null;
                invalidate();
                if (listener != null) listener.onPress(k);
                // 손가락이 닿은 때(e.getEventTime)부터 글자를 보내기까지 걸린 시간을 잰다.
                long took = SystemClock.uptimeMillis() - e.getEventTime();
                if (took >= 0 && took < 2000) {
                    latSum += took;
                    latCount++;
                    if (took > latMax) latMax = took;
                }
                return true;
            }
            case MotionEvent.ACTION_MOVE: {
                for (int i = 0; i < e.getPointerCount(); i++) {
                    Pointer p = pointers.get(e.getPointerId(i));
                    if (p == null) continue;
                    float dx = e.getX(i) - p.x;
                    float dy = e.getY(i) - p.y;
                    if (!p.moved && Math.hypot(dx, dy) > slop * 2) {
                        p.moved = true;
                        handler.removeCallbacks(p.longTask);
                    }
                    if (listener != null) listener.onDrag(p.key, dx);
                }
                return true;
            }
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_POINTER_UP: {
                int idx = e.getActionIndex();
                release(e.getPointerId(idx), e.getX(idx), false);
                return true;
            }
            case MotionEvent.ACTION_CANCEL: {
                for (int i = 0; i < e.getPointerCount(); i++) release(e.getPointerId(i), e.getX(i), true);
                return true;
            }
            default:
                return true;
        }
    }

    /** 마지막으로 누른 자리: 키 가장자리에 얼마나 가까웠는지(0 가운데~1 가장자리)와 가장 가까운 다른 키. */
    public static long latSum, latMax;
    public static int latCount;
    public float touchEdge;
    public Key touchAlt;

    private void measureTouch(Key k, float x, float y) {
        RectF r = k.rect;
        float ex = Math.abs(x - r.centerX()) / Math.max(1f, r.width() / 2f);
        float ey = Math.abs(y - r.centerY()) / Math.max(1f, r.height() / 2f);
        touchEdge = Math.min(1f, Math.max(ex, ey * 0.8f));
        touchAlt = null;
        float best = Float.MAX_VALUE;
        for (Row row : rows) {
            for (Key o : row.keys) {
                if (o == k || o.spacer) continue;
                float dx = Math.max(Math.max(o.rect.left - x, 0), x - o.rect.right);
                float dy = Math.max(Math.max(o.rect.top - y, 0), y - o.rect.bottom);
                float d = dx * dx + dy * dy;
                if (d < best) {
                    best = d;
                    touchAlt = o;
                }
            }
        }
    }

    private void releaseAllExcept(int keepId, MotionEvent e) {
        for (int i = 0; i < e.getPointerCount(); i++) {
            int id = e.getPointerId(i);
            if (id != keepId && pointers.get(id) != null) release(id, e.getX(i), false);
        }
    }

    private void release(int id, float x, boolean cancelled) {
        Pointer p = pointers.get(id);
        pointers.remove(id);
        if (p == null) return;
        handler.removeCallbacks(p.longTask);
        p.key.pressed = false;
        p.key.releasedAt = SystemClock.uptimeMillis();
        if (previewKey == p.key) previewKey = null;
        invalidate();
        if (listener != null) listener.onRelease(p.key, x - p.x, cancelled || p.longDone);
    }
}
