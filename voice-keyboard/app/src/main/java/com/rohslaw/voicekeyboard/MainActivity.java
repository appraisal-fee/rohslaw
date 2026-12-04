package com.rohslaw.voicekeyboard;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.net.Uri;
import android.os.Bundle;
import android.provider.Settings;
import android.text.InputType;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.InputMethodInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.Button;
import android.widget.CompoundButton;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

import java.util.ArrayList;
import java.util.List;

/** 설정 화면: 사용 준비, 옵션, 문구·사전 관리. */
public class MainActivity extends Activity {

    private static final int REQ_MIC = 1;

    private LinearLayout box;
    private Row rowEnable;
    private Row rowMic;
    private Row rowLayout;
    private Row rowTop;
    private Row rowSilence;
    private Row rowPick;
    private Row rowEngine;
    private Row rowPhrases;
    private Row rowDict;

    /** 제목 + 상태 글 + 오른쪽 단추로 된 한 줄. 모든 줄이 같은 틀을 쓴다. */
    private static final class Row {
        TextView title;
        TextView state;
        Button button;
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setTitle("말로 쓰는 키보드 설정");

        ScrollView scroll = new ScrollView(this);
        box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(20), dp(4), dp(20), dp(28));
        scroll.addView(box, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        setContentView(scroll);

        section("쓰는 법");
        step("1. 아래 '사용 준비'에서 이 키보드를 켜고 기본 키보드로 정합니다. 천지인·쿼티 자판이 들어 있어 이것 하나로 씁니다.");
        step("2. 스페이스바를 오른쪽에서 왼쪽으로 밀면 말하기가 시작됩니다. 다시 밀거나 위 줄 마이크를 누르면 멈춥니다.");
        step("3. 스페이스바를 왼쪽에서 오른쪽으로 밀면 한글과 영어가 바뀝니다.");
        step("4. 키보드 위 줄에는 자주 쓰는 문구나 숫자를 둘 수 있습니다(아래 '자판'에서 고름). ⚙를 길게 누르면 다른 키보드로 바꿉니다.");

        section("사용 준비");
        rowEnable = row("① 키보드 사용 설정", "열기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                startActivity(new Intent(Settings.ACTION_INPUT_METHOD_SETTINGS));
            }
        });
        rowPick = row("② 기본 키보드로 정하기", "선택", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
                if (imm != null) imm.showInputMethodPicker();
            }
        });
        rowMic = row("③ 마이크 권한", "허용", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQ_MIC);
            }
        });
        hint("①에서 '말로 쓰는 키보드'를 켜고, ②에서 이 키보드를 고르면 어느 앱에서나 이 키보드가 뜹니다. "
                + "삼성 키보드로 돌아가려면 키보드의 ⚙를 길게 누르세요.");

        section("시험 입력");
        EditText test = new EditText(this);
        test.setHint("여기를 눌러 자판과 말하기를 시험해 보세요");
        test.setMinLines(3);
        test.setGravity(Gravity.TOP | Gravity.START);
        test.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        box.addView(test, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        section("자판");
        rowLayout = row("한글 자판", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                chooseLayout();
            }
        });
        rowTop = row("키보드 위 줄", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                chooseTopRow();
            }
        });
        toggle("천지인: 띄어쓰기 한 번에 바로 띄우기", Store.isSpaceOnce(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setSpaceOnce(MainActivity.this, checked);
            }
        });
        hint("끄면 삼성 천지인처럼 글자 뒤 첫 띄어쓰기는 글자 확정, 두 번째가 띄어쓰기입니다. "
                + "같은 자음을 이어 쓸 때(예: ㅋㅋ)는 사이에 띄어쓰기를 한 번 누르면 됩니다.");
        toggle("키를 누를 때 진동", Store.isHaptic(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setHaptic(MainActivity.this, checked);
            }
        });

        section("받아쓰기 옵션");
        toggle("연속 받아쓰기", Store.isContinuous(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setContinuous(MainActivity.this, checked);
            }
        });
        hint("켜면 말을 잠시 멈춰도 다음 말을 이어서 받아 적습니다. 꺼지는 때는 아래 '말이 멈추면 마이크 끄기'에서 정합니다.");
        rowSilence = row("말이 멈추면 마이크 끄기", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                chooseSilence();
            }
        });
        toggle("말로 문장부호·줄바꿈", Store.isPunct(this), new CompoundButton.OnCheckedChangeListener() {
            @Override
            public void onCheckedChanged(CompoundButton b, boolean checked) {
                Store.setPunct(MainActivity.this, checked);
            }
        });
        hint("'마침표', '쉼표', '물음표', '느낌표'라고 말하면 기호로, '줄바꿈'은 다음 줄로, "
                + "'문단바꿈'은 한 줄 띄우고 다음 줄로 바뀝니다. '마침표를'처럼 조사가 붙으면 글자 그대로 적습니다.");
        rowEngine = row("음성 인식 엔진", "변경", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                chooseEngine();
            }
        });
        hint("인식이 잘 안 되면 다른 엔진으로 바꿔 보세요. 음성은 고른 엔진(구글·삼성 등)이 처리하며, "
                + "이 앱은 인터넷 권한이 없어 어떤 내용도 따로 보내지 않습니다.");

        section("문구와 사전");
        rowPhrases = row("자주 쓰는 문구", "관리", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                openList(Store.PHRASES);
            }
        });
        rowDict = row("용어 교정 사전", "관리", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                openList(Store.DICT);
            }
        });
        Row backup = row("백업", "복사", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                copyBackup();
            }
        });
        backup.state.setText("문구와 사전을 글자로 복사합니다");
        Row restore = row("복원", "붙여넣기", new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                restoreBackup();
            }
        });
        restore.state.setText("복사해 둔 백업으로 되돌립니다");

        TextView footer = new TextView(this);
        footer.setGravity(Gravity.CENTER);
        footer.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        footer.setTextColor(getColor(R.color.app_sub));
        footer.setText("개발자 노상엽 · 버전 " + versionName());
        LinearLayout.LayoutParams flp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        flp.topMargin = dp(32);
        box.addView(footer, flp);
    }

    @Override
    protected void onResume() {
        super.onResume();
        refresh();
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) refresh();
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] grantResults) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults);
        if (requestCode != REQ_MIC) return;
        boolean granted = grantResults.length > 0 && grantResults[0] == PackageManager.PERMISSION_GRANTED;
        if (!granted && !shouldShowRequestPermissionRationale(Manifest.permission.RECORD_AUDIO)) {
            // 다시 묻지 않도록 거부된 경우: 앱 정보 화면에서 직접 허용하게 한다.
            Toast.makeText(this, "앱 정보의 '권한'에서 마이크를 허용해 주세요", Toast.LENGTH_LONG).show();
            Intent intent = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                    Uri.fromParts("package", getPackageName(), null));
            startActivity(intent);
        }
        refresh();
    }

    // ───────────────────────── 상태 표시 ─────────────────────────

    private void refresh() {
        if (rowEnable == null) return;
        int ms = Store.getSilenceMs(this);
        rowSilence.state.setText(ms == 0 ? "끄지 않음 (1분 동안 말이 없으면 끔)" : (ms / 1000) + "초 동안 말이 없으면 끔");
        rowTop.state.setText("numbers".equals(Store.getTopRow(this)) ? "숫자 (1~0)" : "자주 쓰는 문구 (인사말 등)");
        rowLayout.state.setText("qwerty".equals(Store.getKoLayout(this)) ? "쿼티 (두벌식)" : "천지인");
        mark(rowEnable, isEnabled(), "사용 중", "꺼져 있음");
        mark(rowMic, hasMic(), "허용됨", "허용 필요");
        mark(rowPick, isSelected(), "기본 키보드로 쓰는 중", "다른 키보드를 쓰는 중");
        rowEngine.state.setText(engineLabel(Store.getEngine(this)));
        rowPhrases.state.setText(Store.getList(this, Store.PHRASES).size() + "개 등록됨");
        rowDict.state.setText(Store.getList(this, Store.DICT).size() + "개 등록됨");
    }

    private void mark(Row row, boolean ok, String yes, String no) {
        row.state.setText(ok ? yes : no);
        row.state.setTextColor(getColor(ok ? R.color.app_ok : R.color.app_warn));
    }

    private boolean isEnabled() {
        InputMethodManager imm = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
        if (imm == null) return false;
        for (InputMethodInfo info : imm.getEnabledInputMethodList()) {
            if (getPackageName().equals(info.getPackageName())) return true;
        }
        return false;
    }

    private boolean hasMic() {
        return checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED;
    }

    private boolean isSelected() {
        String current = Settings.Secure.getString(getContentResolver(), Settings.Secure.DEFAULT_INPUT_METHOD);
        return current != null && current.startsWith(getPackageName() + "/");
    }

    private String versionName() {
        try {
            PackageInfo info = getPackageManager().getPackageInfo(getPackageName(), 0);
            return info.versionName;
        } catch (PackageManager.NameNotFoundException e) {
            return "";
        }
    }

    // ───────────────────────── 인식 엔진 ─────────────────────────

    private List<ResolveInfo> engines() {
        return getPackageManager().queryIntentServices(new Intent("android.speech.RecognitionService"), 0);
    }

    private String engineLabel(String flat) {
        if (flat == null || flat.isEmpty()) return "휴대폰 기본 엔진";
        for (ResolveInfo info : engines()) {
            ComponentName cn = new ComponentName(info.serviceInfo.packageName, info.serviceInfo.name);
            if (cn.flattenToString().equals(flat)) return String.valueOf(info.loadLabel(getPackageManager()));
        }
        return "휴대폰 기본 엔진";
    }

    private void chooseSilence() {
        final int[] values = {1000, 2000, 3000, 5000, 0};
        String[] labels = {"1초", "2초 (기본)", "3초", "5초", "끄지 않음"};
        int now = Store.getSilenceMs(this);
        int checked = 1;
        for (int i = 0; i < values.length; i++) if (values[i] == now) checked = i;
        new AlertDialog.Builder(this)
                .setTitle("말이 멈추면 마이크 끄기")
                .setSingleChoiceItems(labels, checked, new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        Store.setSilenceMs(MainActivity.this, values[which]);
                        dialog.dismiss();
                        refresh();
                    }
                })
                .setNegativeButton("취소", null)
                .show();
    }

    private void chooseTopRow() {
        final String[] values = {"phrases", "numbers"};
        String[] labels = {"자주 쓰는 문구 (인사말 등)", "숫자 (1~0)"};
        int checked = "numbers".equals(Store.getTopRow(this)) ? 1 : 0;
        new AlertDialog.Builder(this)
                .setTitle("키보드 위 줄")
                .setSingleChoiceItems(labels, checked, new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        Store.setTopRow(MainActivity.this, values[which]);
                        dialog.dismiss();
                        refresh();
                    }
                })
                .setNegativeButton("취소", null)
                .show();
    }

    private void chooseLayout() {
        final String[] values = {"cji", "qwerty"};
        String[] labels = {"천지인", "쿼티 (두벌식)"};
        int checked = "qwerty".equals(Store.getKoLayout(this)) ? 1 : 0;
        new AlertDialog.Builder(this)
                .setTitle("한글 자판")
                .setSingleChoiceItems(labels, checked, new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        Store.setKoLayout(MainActivity.this, values[which]);
                        dialog.dismiss();
                        refresh();
                    }
                })
                .setNegativeButton("취소", null)
                .show();
    }

    private void chooseEngine() {
        final List<String> values = new ArrayList<>();
        List<String> labels = new ArrayList<>();
        values.add("");
        labels.add("휴대폰 기본 엔진");
        for (ResolveInfo info : engines()) {
            ComponentName cn = new ComponentName(info.serviceInfo.packageName, info.serviceInfo.name);
            values.add(cn.flattenToString());
            labels.add(String.valueOf(info.loadLabel(getPackageManager())));
        }
        int checked = Math.max(0, values.indexOf(Store.getEngine(this)));
        new AlertDialog.Builder(this)
                .setTitle("음성 인식 엔진")
                .setSingleChoiceItems(labels.toArray(new String[0]), checked, new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        Store.setEngine(MainActivity.this, values.get(which));
                        dialog.dismiss();
                        refresh();
                    }
                })
                .setNegativeButton("취소", null)
                .show();
    }

    // ───────────────────────── 문구·사전 ─────────────────────────

    private void openList(int kind) {
        Intent intent = new Intent(this, ListEditActivity.class);
        intent.putExtra(ListEditActivity.EXTRA_KIND, kind);
        startActivity(intent);
    }

    private void copyBackup() {
        ClipboardManager cm = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
        if (cm == null) return;
        cm.setPrimaryClip(ClipData.newPlainText("말로 쓰는 키보드 백업", Store.exportAll(this)));
        Toast.makeText(this, "복사했습니다. 메모 앱 등에 붙여넣어 보관하세요", Toast.LENGTH_LONG).show();
    }

    private void restoreBackup() {
        final EditText input = new EditText(this);
        input.setHint("복사해 둔 백업 내용을 여기에 붙여넣으세요");
        input.setMinLines(4);
        input.setGravity(Gravity.TOP | Gravity.START);
        LinearLayout wrap = new LinearLayout(this);
        wrap.setPadding(dp(20), dp(8), dp(20), 0);
        wrap.addView(input, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        new AlertDialog.Builder(this)
                .setTitle("백업으로 되돌리기")
                .setMessage("지금 등록된 문구와 사전은 백업 내용으로 바뀝니다.")
                .setView(wrap)
                .setPositiveButton("되돌리기", new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        boolean ok = Store.importAll(MainActivity.this, input.getText().toString());
                        Toast.makeText(MainActivity.this,
                                ok ? "되돌렸습니다" : "백업 내용이 올바르지 않습니다", Toast.LENGTH_LONG).show();
                        refresh();
                    }
                })
                .setNegativeButton("취소", null)
                .show();
    }

    // ───────────────────────── 화면 구성 도우미 ─────────────────────────

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private void section(String title) {
        TextView view = new TextView(this);
        view.setText(title);
        view.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        view.setTextColor(getColor(R.color.app_accent));
        view.setTypeface(view.getTypeface(), android.graphics.Typeface.BOLD);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(24);
        lp.bottomMargin = dp(4);
        box.addView(view, lp);

        View line = new View(this);
        line.setBackgroundColor(getColor(R.color.app_line));
        box.addView(line, new LinearLayout.LayoutParams(LinearLayout.LayoutParams.MATCH_PARENT, dp(1)));
    }

    private void step(String text) {
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        view.setTextColor(0xFF1B1F26);
        view.setLineSpacing(dp(3), 1f);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(10);
        box.addView(view, lp);
    }

    private void hint(String text) {
        TextView view = new TextView(this);
        view.setText(text);
        view.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        view.setTextColor(getColor(R.color.app_sub));
        view.setLineSpacing(dp(3), 1f);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        lp.bottomMargin = dp(6);
        box.addView(view, lp);
    }

    private Row row(String title, String buttonText, View.OnClickListener listener) {
        Row row = new Row();

        LinearLayout line = new LinearLayout(this);
        line.setOrientation(LinearLayout.HORIZONTAL);
        line.setGravity(Gravity.CENTER_VERTICAL);
        line.setMinimumHeight(dp(64));

        LinearLayout texts = new LinearLayout(this);
        texts.setOrientation(LinearLayout.VERTICAL);

        row.title = new TextView(this);
        row.title.setText(title);
        row.title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        row.title.setTextColor(0xFF1B1F26);
        texts.addView(row.title);

        row.state = new TextView(this);
        row.state.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        row.state.setTextColor(getColor(R.color.app_sub));
        texts.addView(row.state);

        line.addView(texts, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));

        row.button = new Button(this);
        row.button.setText(buttonText);
        row.button.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        row.button.setAllCaps(false);
        row.button.setOnClickListener(listener);
        line.addView(row.button, new LinearLayout.LayoutParams(dp(104), dp(48)));

        box.addView(line, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));
        return row;
    }

    private void toggle(String title, boolean checked, CompoundButton.OnCheckedChangeListener listener) {
        Switch sw = new Switch(this);
        sw.setText(title);
        sw.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        sw.setTextColor(0xFF1B1F26);
        sw.setChecked(checked);
        sw.setMinHeight(dp(56));
        sw.setOnCheckedChangeListener(listener);
        box.addView(sw, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));
    }
}
