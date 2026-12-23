package com.rohslaw.voicekeyboard;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.provider.MediaStore;
import android.text.InputType;
import android.util.TypedValue;
import android.view.Gravity;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import android.content.IntentSender;
import android.graphics.Rect;

import com.google.mlkit.vision.common.InputImage;
import com.google.mlkit.vision.documentscanner.GmsDocumentScannerOptions;
import com.google.mlkit.vision.documentscanner.GmsDocumentScanning;
import com.google.mlkit.vision.documentscanner.GmsDocumentScanningResult;
import com.google.mlkit.vision.text.Text;
import com.google.mlkit.vision.text.TextRecognition;
import com.google.mlkit.vision.text.TextRecognizer;
import com.google.mlkit.vision.text.korean.KoreanTextRecognizerOptions;

import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/**
 * 📷 찍어서 넣기: 카메라로 찍거나 사진을 고르면 글자를 읽어(휴대폰 안에서, 인터넷 없이) 보여 주고,
 * 고친 뒤 '넣기'를 누르면 키보드가 원래 글 칸에 넣는다.
 */
public class CaptureActivity extends Activity {
    private static final int REQ_CAMERA = 1;
    private static final int REQ_PICK = 2;
    private static final int REQ_SCAN = 3;

    /** 키보드가 다음에 글 칸으로 돌아갈 때 넣을 글. */
    static String pending;
    static long pendingAt;

    private TextView status;
    private EditText result;
    private CheckBox join;
    private CheckBox table;
    private CheckBox fix;
    private String raw = "";
    private final List<Text> readTexts = new ArrayList<>();     // 이번에 읽은 장들 (보기 바꾸면 다시 꾸밈)
    private final List<String> readRaws = new ArrayList<>();
    private TextRecognizer recognizer;

    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        setTitle("찍어서 넣기");
        int pad = dp(16);
        ScrollView scroll = new ScrollView(this);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(pad, pad, pad, pad);
        scroll.addView(box);

        LinearLayout top = new LinearLayout(this);
        top.setOrientation(LinearLayout.HORIZONTAL);
        Button scan = button("📄 문서 찍기");
        scan.setOnClickListener(v -> openScanner());
        Button shoot = button("📷 그냥 찍기");
        shoot.setOnClickListener(v -> openCamera());
        Button pick = button("🖼 사진");
        pick.setOnClickListener(v -> openPicker());
        top.addView(scan, weight());
        top.addView(shoot, weight());
        top.addView(pick, weight());
        box.addView(top);

        status = new TextView(this);
        status.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        status.setPadding(0, dp(12), 0, dp(8));
        status.setText("'문서 찍기'는 비스듬히 찍은 종이도 반듯하게 펴서 읽습니다. 사진은 휴대폰 밖으로 나가지 않고, 읽은 뒤 지웁니다.");
        box.addView(status);

        join = new CheckBox(this);
        join.setText("줄바꿈을 합쳐 문장으로 잇기");
        join.setChecked(Store.flagOn(this, "ocr_join", true));
        join.setOnCheckedChangeListener((b, c) -> {
            Store.setFlagOn(this, "ocr_join", c);
            reformat();
        });
        box.addView(join);
        table = new CheckBox(this);
        table.setText("표로 읽기 (칸을 탭으로 나눔)");
        table.setChecked(Store.flagOn(this, "ocr_table", false));
        table.setOnCheckedChangeListener((b, c) -> {
            Store.setFlagOn(this, "ocr_table", c);
            reformat();
        });
        box.addView(table);
        fix = new CheckBox(this);
        fix.setText("교정 사전 적용");
        fix.setChecked(Store.flagOn(this, "ocr_fix", true));
        fix.setOnCheckedChangeListener((b, c) -> {
            Store.setFlagOn(this, "ocr_fix", c);
            reformat();
        });
        box.addView(fix);

        result = new EditText(this);
        result.setHint("읽은 글이 여기에 나옵니다. 넣기 전에 고칠 수 있습니다.");
        result.setMinLines(8);
        result.setGravity(Gravity.TOP | Gravity.START);
        result.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        box.addView(result, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT));

        LinearLayout bottom = new LinearLayout(this);
        bottom.setOrientation(LinearLayout.HORIZONTAL);
        bottom.setPadding(0, dp(12), 0, 0);
        Button cancel = button("취소");
        cancel.setOnClickListener(v -> finish());
        Button send = button("보내기");
        send.setOnClickListener(v -> {
            String t = result.getText().toString();
            if (t.trim().isEmpty()) return;
            Intent i = new Intent(Intent.ACTION_SEND);
            i.setType("text/plain");
            i.putExtra(Intent.EXTRA_TEXT, t);
            startActivity(Intent.createChooser(i, "읽은 글 보내기 (PC 카카오톡·메일 등)"));
        });
        Button copy = button("복사");
        copy.setOnClickListener(v -> {
            ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("찍어서 넣기", result.getText()));
            Toast.makeText(this, "복사했습니다", Toast.LENGTH_SHORT).show();
        });
        Button insert = button("넣기");
        insert.setOnClickListener(v -> {
            String t = result.getText().toString();
            if (t.trim().isEmpty()) {
                Toast.makeText(this, "넣을 글이 없습니다", Toast.LENGTH_SHORT).show();
                return;
            }
            pending = t;
            pendingAt = System.currentTimeMillis();
            finish();
        });
        bottom.addView(cancel, weight());
        bottom.addView(send, weight());
        bottom.addView(copy, weight());
        bottom.addView(insert, weight());
        box.addView(bottom);

        setContentView(scroll);
        recognizer = TextRecognition.getClient(new KoreanTextRecognizerOptions.Builder().build());
        if (saved == null) {
            if ("pick".equals(getIntent().getStringExtra("start"))) openPicker();
            else openScanner();
        }
    }

    @Override
    protected void onDestroy() {
        if (recognizer != null) recognizer.close();
        //noinspection ResultOfMethodCallIgnored
        PhotoProvider.file(this).delete();
        super.onDestroy();
    }

    /** 구글 문서 스캐너: 종이 가장자리를 찾아 반듯하게 펴 준다 (구글 Play 서비스가 처음 쓸 때 내려받음). */
    private void openScanner() {
        GmsDocumentScannerOptions opts = new GmsDocumentScannerOptions.Builder()
                .setGalleryImportAllowed(true)
                .setPageLimit(5)
                .setResultFormats(GmsDocumentScannerOptions.RESULT_FORMAT_JPEG)
                .setScannerMode(GmsDocumentScannerOptions.SCANNER_MODE_FULL)
                .build();
        try {
            GmsDocumentScanning.getClient(opts).getStartScanIntent(this)
                    .addOnSuccessListener(sender -> {
                        try {
                            startIntentSenderForResult(sender, REQ_SCAN, null, 0, 0, 0);
                        } catch (IntentSender.SendIntentException e) {
                            openCamera();
                        }
                    })
                    .addOnFailureListener(e -> {
                        status.setText("문서 찍기를 쓸 수 없어 카메라로 찍습니다.");
                        openCamera();
                    });
        } catch (RuntimeException e) {
            openCamera();
        }
    }

    private void openCamera() {
        Intent i = new Intent(MediaStore.ACTION_IMAGE_CAPTURE);
        Uri out = PhotoProvider.uri();
        i.putExtra(MediaStore.EXTRA_OUTPUT, out);
        i.setClipData(ClipData.newRawUri("", out));
        i.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
        try {
            startActivityForResult(i, REQ_CAMERA);
        } catch (ActivityNotFoundException | SecurityException e) {
            status.setText("카메라 앱을 열 수 없습니다. '사진 고르기'를 쓰세요.");
        }
    }

    private void openPicker() {
        Intent i = new Intent(Intent.ACTION_GET_CONTENT);
        i.setType("image/*");
        i.addCategory(Intent.CATEGORY_OPENABLE);
        try {
            startActivityForResult(Intent.createChooser(i, "사진 고르기"), REQ_PICK);
        } catch (ActivityNotFoundException e) {
            status.setText("사진을 고를 앱이 없습니다.");
        }
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if (res != RESULT_OK) return;
        if (req == REQ_SCAN) {
            GmsDocumentScanningResult r = GmsDocumentScanningResult.fromActivityResultIntent(data);
            if (r == null || r.getPages() == null || r.getPages().isEmpty()) return;
            pages = new ArrayList<>();
            for (GmsDocumentScanningResult.Page pg : r.getPages()) pages.add(pg.getImageUri());
            readNext();
            return;
        }
        Uri uri = req == REQ_CAMERA ? PhotoProvider.uri() : data == null ? null : data.getData();
        if (uri == null) return;
        readUri(uri);
    }

    private List<Uri> pages = new ArrayList<>();

    /** 문서 스캐너로 찍은 여러 장을 차례로 읽어 이어 붙인다. */
    private void readNext() {
        if (pages.isEmpty()) return;
        readUri(pages.remove(0));
    }

    private void readUri(Uri uri) {
        status.setText("글자를 읽는 중…");
        InputImage image;
        try {
            image = InputImage.fromFilePath(this, uri);
        } catch (IOException | RuntimeException e) {
            status.setText("사진을 열 수 없습니다.");
            return;
        }
        recognizer.process(image)
                .addOnSuccessListener(this::onText)
                .addOnFailureListener(e -> status.setText("글자를 읽지 못했습니다: " + e.getMessage()));
    }

    private void onText(Text text) {
        StringBuilder sb = new StringBuilder();
        for (Text.TextBlock b : text.getTextBlocks()) {
            if (sb.length() > 0) sb.append("\n\n");
            sb.append(b.getText());
        }
        raw = sb.toString().trim();
        if (raw.isEmpty()) {
            status.setText("글자를 찾지 못했습니다. 밝은 곳에서 글자가 화면에 크게 들어오게 다시 찍어 보세요.");
            readNext();
            return;
        }
        readTexts.add(text);
        readRaws.add(raw);
        String cur = result.getText().toString().trim();
        String add = format(text, raw);
        result.setText(cur.isEmpty() ? add : cur + "\n" + add);   // 여러 장을 이어서 읽을 수 있다
        result.setSelection(result.getText().length());
        status.setText("읽었습니다. 틀린 곳을 고친 뒤 '넣기'를 누르세요. 더 찍으면 아래에 이어 붙습니다.");
        //noinspection ResultOfMethodCallIgnored
        PhotoProvider.file(this).delete();
        readNext();
    }

    private void reformat() {
        if (readTexts.isEmpty()) return;
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < readTexts.size(); i++) {
            if (sb.length() > 0) sb.append('\n');
            sb.append(format(readTexts.get(i), readRaws.get(i)));
        }
        result.setText(sb.toString());
    }

    private String format(Text text, String plain) {
        String out = table.isChecked() ? toTable(text) : shape(plain);
        if (fix.isChecked()) {
            List<String[]> dict = Store.getList(this, Store.DICT);
            StringBuilder sb = new StringBuilder();
            for (String line : out.split("\n", -1)) {
                if (sb.length() > 0) sb.append('\n');
                String[] cells = line.split("\t", -1);
                for (int i = 0; i < cells.length; i++) {
                    if (i > 0) sb.append('\t');
                    sb.append(cells[i].trim().isEmpty() ? cells[i] : TextProcessor.apply(cells[i], dict, false));
                }
            }
            out = sb.toString();
        }
        return out;
    }

    /** 칸이 있는 글(검사 결과지 등) → 칸마다 탭으로 나눈 글. 낱말 상자 위치로 줄·칸·열을 맞춘다. */
    static String toTable(Text text) {
        List<float[]> words = new ArrayList<>();      // y, h, x, w
        List<String> wt = new ArrayList<>();
        for (Text.TextBlock b : text.getTextBlocks()) {
            for (Text.Line l : b.getLines()) {
                for (Text.Element e : l.getElements()) {
                    Rect r = e.getBoundingBox();
                    if (r == null || e.getText().trim().isEmpty()) continue;
                    words.add(new float[]{r.top, r.height(), r.left, r.width(), wt.size()});
                    wt.add(e.getText());
                }
            }
        }
        if (words.isEmpty()) return "";
        List<Float> hs = new ArrayList<>();
        for (float[] w : words) hs.add(w[1]);
        Collections.sort(hs);
        float unit = Math.max(8f, hs.get(hs.size() / 2));
        Collections.sort(words, (a, b) -> a[0] != b[0] ? Float.compare(a[0], b[0]) : Float.compare(a[2], b[2]));
        List<List<float[]>> rows = new ArrayList<>();
        List<Float> rowY = new ArrayList<>();
        for (float[] w : words) {
            int n = rows.size();
            if (n > 0 && Math.abs(w[0] - rowY.get(n - 1)) < unit * 0.6f) rows.get(n - 1).add(w);
            else {
                List<float[]> nr = new ArrayList<>();
                nr.add(w);
                rows.add(nr);
                rowY.add(w[0]);
            }
        }
        List<List<Object[]>> cellRows = new ArrayList<>();   // [x, text]
        List<Float> starts = new ArrayList<>();
        for (List<float[]> ws : rows) {
            Collections.sort(ws, (a, b) -> Float.compare(a[2], b[2]));
            List<Object[]> cells = new ArrayList<>();
            Object[] cur = null;
            float end = 0;
            for (float[] w : ws) {
                String t = wt.get((int) w[4]);
                if (cur != null && w[2] - end <= unit * 1.2f) cur[1] = cur[1] + " " + t;
                else {
                    cur = new Object[]{w[2], t};
                    cells.add(cur);
                    starts.add(w[2]);
                }
                end = w[2] + w[3];
            }
            cellRows.add(cells);
        }
        Collections.sort(starts);
        List<Float> centers = new ArrayList<>();
        float sum = 0, last = -1e9f;
        int cnt = 0;
        for (float x : starts) {
            if (cnt > 0 && x - last >= unit * 1.5f) {
                centers.add(sum / cnt);
                sum = 0;
                cnt = 0;
            }
            sum += x;
            cnt++;
            last = x;
        }
        if (cnt > 0) centers.add(sum / cnt);
        StringBuilder out = new StringBuilder();
        for (List<Object[]> cells : cellRows) {
            String[] row = new String[centers.size()];
            for (Object[] c : cells) {
                float x = (Float) c[0];
                int best = 0;
                for (int k = 1; k < centers.size(); k++) {
                    if (Math.abs(centers.get(k) - x) < Math.abs(centers.get(best) - x)) best = k;
                }
                row[best] = row[best] == null ? (String) c[1] : row[best] + " " + c[1];
            }
            int n = row.length;
            while (n > 0 && row[n - 1] == null) n--;
            if (out.length() > 0) out.append('\n');
            for (int k = 0; k < n; k++) {
                if (k > 0) out.append('\t');
                out.append(row[k] == null ? "" : row[k]);
            }
        }
        return out.toString();
    }

    /** 줄 끝에서 끊긴 문장을 잇는다. 빈 줄(문단)은 남긴다. */
    private String shape(String s) {
        if (!join.isChecked()) return s;
        StringBuilder out = new StringBuilder();
        for (String para : s.split("\n\\s*\n")) {
            if (out.length() > 0) out.append("\n");
            StringBuilder p = new StringBuilder();
            for (String line : para.split("\n")) {
                line = line.trim();
                if (line.isEmpty()) continue;
                if (p.length() > 0) {
                    char last = p.charAt(p.length() - 1);
                    if (last != '-') p.append(' ');
                    else p.setLength(p.length() - 1);
                }
                p.append(line);
            }
            out.append(p);
        }
        return out.toString();
    }

    private Button button(String text) {
        Button b = new Button(this);
        b.setText(text);
        b.setAllCaps(false);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        return b;
    }

    private LinearLayout.LayoutParams weight() {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, dp(52), 1f);
        lp.setMargins(dp(4), 0, dp(4), 0);
        return lp;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }
}
