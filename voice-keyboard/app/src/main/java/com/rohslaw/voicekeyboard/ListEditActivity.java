package com.rohslaw.voicekeyboard;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.DialogInterface;
import android.os.Bundle;
import android.text.TextUtils;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.BaseAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ListView;
import android.widget.TextView;
import android.widget.Toast;

import java.util.Collections;
import java.util.List;

/** 자주 쓰는 문구 / 용어 교정 사전을 추가·수정·삭제·순서 변경하는 화면. */
public class ListEditActivity extends Activity {

    public static final String EXTRA_KIND = "kind";

    private int kind;
    private List<String[]> items;
    private final ItemAdapter adapter = new ItemAdapter();

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        kind = getIntent().getIntExtra(EXTRA_KIND, Store.PHRASES);
        items = Store.getList(this, kind);
        setTitle(kind == Store.PHRASES ? "자주 쓰는 문구" : kind == Store.SHORTCUTS ? "텍스트 단축어"
                : kind == Store.SURVEY ? "동의서·설문 빠른 답" : "용어 교정 사전");

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);

        TextView hint = new TextView(this);
        hint.setText(kind == Store.SURVEY
                ? "공용 기기 모드에서 동의서·설문의 의견란·기타 칸을 누르면 위 줄에 버튼으로 나옵니다. "
                + "환자가 누르면 그 답이 바로 들어갑니다. 버튼 이름을 비우면 답 글이 그대로 버튼에 나옵니다."
                : kind == Store.PHRASES
                ? "키보드 ☰ → 💬 문구(위 줄을 늘 보이게 했으면 위 줄)에 버튼으로 나옵니다. 누르면 문구가 바로 입력됩니다. "
                + "문구에 {오늘} {어제} {내일} {요일} {시간}을 넣으면 그때 날짜·시각으로 바뀝니다."
                : kind == Store.SHORTCUTS
                ? "단축어를 치고 띄어쓰기(천지인은 두 번)를 누르면 펼쳐집니다. 바로 뒤 ⌫를 누르면 단축어로 되돌아갑니다. "
                + "펼칠 글에 {오늘} {요일} {시간} 등을 넣을 수 있습니다."
                : "자주 틀리는 말을 올바른 말로 자동으로 바꿉니다 (말로 입력할 때, 그리고 손으로 칠 때 띄어쓰기를 누르면). "
                + "세 글자 이상이면 띄어쓰기가 달라도 찾아서 바꿉니다.");
        hint.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        hint.setTextColor(getColor(R.color.app_sub));
        hint.setLineSpacing(dp(3), 1f);
        hint.setPadding(dp(20), dp(14), dp(20), dp(10));
        root.addView(hint, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT));

        ListView list = new ListView(this);
        list.setAdapter(adapter);
        root.addView(list, new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, 0, 1f));

        Button add = new Button(this);
        add.setText("추가");
        add.setAllCaps(false);
        add.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        add.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                edit(-1);
            }
        });
        LinearLayout.LayoutParams alp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, dp(52));
        alp.setMargins(dp(16), dp(8), dp(16), dp(16));
        root.addView(add, alp);

        setContentView(root);
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private void save() {
        Store.setList(this, kind, items);
        adapter.notifyDataSetChanged();
    }

    private void move(int from, int to) {
        if (to < 0 || to >= items.size()) return;
        Collections.swap(items, from, to);
        save();
    }

    private void edit(final int index) {
        final boolean isNew = index < 0;
        final EditText first = new EditText(this);
        final EditText second = new EditText(this);
        first.setSingleLine(true);
        if (kind == Store.PHRASES || kind == Store.SURVEY) {
            first.setHint("버튼 이름 (예: 인사)");
            second.setHint("입력될 문구");
            second.setMinLines(3);
            second.setGravity(Gravity.TOP | Gravity.START);
        } else if (kind == Store.SHORTCUTS) {
            first.setHint("단축어 (예: ㅇㄴㅎ)");
            second.setHint("펼쳐질 글 (예: 안녕하세요.)");
            second.setMinLines(2);
            second.setGravity(Gravity.TOP | Gravity.START);
        } else {
            first.setHint("잘못 인식되는 말 (예: 카톡 방)");
            second.setHint("바꿀 말 (예: 카톡방)");
            second.setSingleLine(true);
        }
        if (!isNew) {
            first.setText(items.get(index)[0]);
            second.setText(items.get(index)[1]);
        }

        LinearLayout wrap = new LinearLayout(this);
        wrap.setOrientation(LinearLayout.VERTICAL);
        wrap.setPadding(dp(20), dp(8), dp(20), 0);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        wrap.addView(first, lp);
        wrap.addView(second, lp);

        AlertDialog.Builder builder = new AlertDialog.Builder(this)
                .setTitle(isNew ? "추가" : "수정")
                .setView(wrap)
                .setPositiveButton("저장", new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        String a = first.getText().toString().trim();
                        String b = second.getText().toString();
                        if (kind == Store.SHORTCUTS) {
                            if (a.isEmpty() || a.contains(" ")) {
                                toast("단축어는 띄어쓰기 없이 적어 주세요");
                                return;
                            }
                            if (b.trim().isEmpty()) {
                                toast("펼쳐질 글을 적어 주세요");
                                return;
                            }
                        } else if (kind == Store.PHRASES || kind == Store.SURVEY) {
                            if (b.trim().isEmpty()) {
                                toast("입력될 문구를 적어 주세요");
                                return;
                            }
                        } else {
                            b = b.trim();
                            if (a.isEmpty()) {
                                toast("잘못 인식되는 말을 적어 주세요");
                                return;
                            }
                        }
                        if (isNew) {
                            items.add(new String[]{a, b});
                        } else {
                            items.set(index, new String[]{a, b});
                        }
                        save();
                    }
                })
                .setNegativeButton("취소", null);
        if (!isNew) {
            builder.setNeutralButton("삭제", new DialogInterface.OnClickListener() {
                @Override
                public void onClick(DialogInterface dialog, int which) {
                    items.remove(index);
                    save();
                }
            });
        }
        builder.show();
    }

    private void toast(String text) {
        Toast.makeText(this, text, Toast.LENGTH_SHORT).show();
    }

    private final class ItemAdapter extends BaseAdapter {

        @Override
        public int getCount() {
            return items == null ? 0 : items.size();
        }

        @Override
        public Object getItem(int position) {
            return items.get(position);
        }

        @Override
        public long getItemId(int position) {
            return position;
        }

        @Override
        public View getView(final int position, View convertView, ViewGroup parent) {
            LinearLayout line = new LinearLayout(ListEditActivity.this);
            line.setOrientation(LinearLayout.HORIZONTAL);
            line.setGravity(Gravity.CENTER_VERTICAL);
            line.setMinimumHeight(dp(68));
            line.setPadding(dp(20), dp(6), dp(12), dp(6));

            String[] item = items.get(position);

            LinearLayout texts = new LinearLayout(ListEditActivity.this);
            texts.setOrientation(LinearLayout.VERTICAL);

            TextView top = new TextView(ListEditActivity.this);
            top.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
            top.setTextColor(0xFF1B1F26);
            top.setSingleLine(true);
            top.setEllipsize(TextUtils.TruncateAt.END);
            top.setText(item[0].isEmpty() ? "(이름 없음)" : item[0]);
            texts.addView(top);

            TextView bottom = new TextView(ListEditActivity.this);
            bottom.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
            bottom.setTextColor(getColor(R.color.app_sub));
            bottom.setSingleLine(true);
            bottom.setEllipsize(TextUtils.TruncateAt.END);
            String second = item[1].replace('\n', ' ');
            bottom.setText(kind == Store.PHRASES || kind == Store.SURVEY ? second : "→ " + second);
            texts.addView(bottom);

            texts.setOnClickListener(new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    edit(position);
                }
            });
            line.addView(texts, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));

            line.addView(arrow("▲", position > 0, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    move(position, position - 1);
                }
            }), new LinearLayout.LayoutParams(dp(48), dp(48)));
            line.addView(arrow("▼", position < items.size() - 1, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    move(position, position + 1);
                }
            }), new LinearLayout.LayoutParams(dp(48), dp(48)));
            return line;
        }

        private Button arrow(String label, boolean enabled, View.OnClickListener listener) {
            Button button = new Button(ListEditActivity.this);
            button.setText(label);
            button.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
            button.setPadding(0, 0, 0, 0);
            button.setFocusable(false);
            button.setEnabled(enabled);
            button.setOnClickListener(listener);
            return button;
        }
    }
}
