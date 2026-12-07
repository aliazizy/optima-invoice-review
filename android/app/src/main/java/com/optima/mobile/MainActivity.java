package com.optima.mobile;

import android.app.Activity;
import android.app.AlertDialog;
import android.os.Bundle;
import android.content.Intent;
import android.content.ClipData;
import android.net.Uri;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.database.Cursor;
import android.widget.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.content.res.ColorStateList;
import android.view.*;
import android.text.InputType;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.json.*;

public class MainActivity extends Activity {
    private LinearLayout root, fields, itemContainer, capturePanel, actions;
    private TextView stage;
    private ProgressBar progress;
    private final int INK=Color.rgb(22,39,52), MUTED=Color.rgb(102,119,127),
        TEAL=Color.rgb(16,104,94), BG=Color.rgb(246,248,247), BORDER=Color.rgb(222,230,226);
    private static final String DEFAULT_API = "http://10.0.2.2:8000";
    private EditText endpoint;
    private TextView status;
    private Button camera, upload, submit, cancel;
    private final Map<String, EditText> inputs = new LinkedHashMap<>();
    private final List<Map<String, EditText>> itemInputs = new ArrayList<>();
    private JSONObject draft;
    private String requestKey = UUID.randomUUID().toString();
    private boolean busy = false;
    private final Uri photoUri = Uri.parse("content://com.optima.mobile.receipts/receipt.jpg");

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(BG);
        getWindow().setNavigationBarColor(BG);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        LinearLayout shell = new LinearLayout(this); shell.setOrientation(LinearLayout.VERTICAL); shell.setBackgroundColor(BG);
        shell.setOnApplyWindowInsetsListener((v,insets) -> {
            v.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),
                insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());
            return insets.consumeSystemWindowInsets();
        });
        setContentView(shell);
        ScrollView scroll = new ScrollView(this); scroll.setFillViewport(true); scroll.setClipToPadding(false);
        shell.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        root = column(); root.setPadding(dp(24),dp(18),dp(24),dp(28));scroll.addView(root);
        LinearLayout header = new LinearLayout(this); header.setGravity(Gravity.CENTER_VERTICAL);root.addView(header);
        TextView brand=label("optima",29,true,INK);header.addView(brand,new LinearLayout.LayoutParams(0,-2,1));
        TextView settings=label("Connection",12,true,TEAL);settings.setGravity(Gravity.CENTER);
        settings.setPadding(dp(16),0,dp(16),0); settings.setBackground(shape(Color.WHITE,18,BORDER));
        header.addView(settings,new LinearLayout.LayoutParams(-2,dp(48)));
        LinearLayout connection=card(root);connection.setVisibility(View.GONE);
        // Local emulator by default; release builds require an explicit HTTPS API.
        endpoint=field(connection,"API address",getPreferences(0).getString("endpoint",DEFAULT_API));
        endpoint.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        TextView help=label("Connect to your invoice workspace.",12,false,MUTED);connection.addView(help);
        settings.setOnClickListener(v -> connection.setVisibility(connection.getVisibility()==View.GONE?View.VISIBLE:View.GONE));
        stage=label("01  CAPTURE    /    02  REVIEW    /    03  SAVE",10,true,TEAL);
        stage.setLetterSpacing(.08f); space(root,28);root.addView(stage);
        capturePanel=column();root.addView(capturePanel);
        space(capturePanel,20);
        TextView title=label("Less paperwork.\nMore possibility.",34,true,INK);title.setLineSpacing(dp(2),1);capturePanel.addView(title);
        TextView subtitle=label("Turn a receipt into a ready-to-save invoice.\nA little help from Gemini. A final check by you.",15,false,MUTED);
        subtitle.setLineSpacing(dp(4),1);space(capturePanel,12);capturePanel.addView(subtitle);
        ReceiptArt art=new ReceiptArt();LinearLayout.LayoutParams artParams=new LinearLayout.LayoutParams(-1,dp(178));
        artParams.topMargin=dp(22);artParams.bottomMargin=dp(6);capturePanel.addView(art,artParams);
        camera=button(capturePanel,"Take receipt photo",this::takePhoto);primary(camera);
        upload=button(capturePanel,"Upload invoice",this::pickInvoice);
        TextView formats=label("PDF, Word, HTML, text or image  ·  Up to 15 MB",11,false,MUTED);
        formats.setGravity(Gravity.CENTER);space(capturePanel,12);capturePanel.addView(formats);
        LinearLayout privacy=card(capturePanel);
        privacy.addView(label("Your review makes it final",14,true,INK));
        TextView detail=label("Gemini reads the details. You can change every field before anything is saved.",13,false,MUTED);
        detail.setLineSpacing(dp(3),1);space(privacy,7);privacy.addView(detail);
        status=label("Ready when you are",13,false,MUTED);space(root,18);root.addView(status);
        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
        progress.setIndeterminate(true);progress.setIndeterminateTintList(ColorStateList.valueOf(TEAL));
        root.addView(progress,new LinearLayout.LayoutParams(-1,dp(4)));progress.setVisibility(View.GONE);
        fields=column();root.addView(fields);
        actions=column();actions.setPadding(dp(24),dp(12),dp(24),dp(12));actions.setBackgroundColor(Color.WHITE);shell.addView(actions);
        submit=button(actions,"Confirm & save invoice",this::submitInvoice);primary(submit);
        cancel=button(actions,"Discard draft",() -> new AlertDialog.Builder(this).setTitle("Discard this invoice?")
            .setMessage("Your unsaved changes will be removed.").setPositiveButton("Discard",(d,w)->clearDraft())
            .setNegativeButton("Keep editing",null).show());
        if(state!=null && state.containsKey("draft")) {
            try {draft=new JSONObject(state.getString("draft"));requestKey=state.getString("key");render();}
            catch(Exception e){status.setText("Could not restore draft");}
        }
        updateButtons();
    }
    private void takePhoto() {
        Intent intent=new Intent(MediaStore.ACTION_IMAGE_CAPTURE);intent.putExtra(MediaStore.EXTRA_OUTPUT,photoUri);
        intent.setClipData(ClipData.newRawUri("Receipt",photoUri));
        intent.addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
        try {startActivityForResult(intent,1);}catch(Exception e){status.setText("No camera application available");}
    }
    private void pickInvoice() {
        Intent intent=new Intent(Intent.ACTION_OPEN_DOCUMENT);intent.setType("*/*");intent.addCategory(Intent.CATEGORY_OPENABLE);
        intent.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"application/pdf","text/plain","text/html","application/xhtml+xml","image/*","application/vnd.openxmlformats-officedocument.wordprocessingml.document"});
        try {startActivityForResult(intent,2);}catch(Exception e){status.setText("No file picker available");}
    }
    private int dp(float value){return Math.round(value*getResources().getDisplayMetrics().density);}
    private LinearLayout column(){LinearLayout v=new LinearLayout(this);v.setOrientation(LinearLayout.VERTICAL);return v;}
    private GradientDrawable shape(int color,int radius,int stroke){
        GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(radius));
        if(stroke!=0)d.setStroke(dp(1),stroke);return d;
    }
    private TextView label(String text,int size,boolean bold,int color){
        TextView v=new TextView(this);v.setText(text);v.setTextSize(size);v.setTextColor(color);
        v.setFontFeatureSettings("kern");v.setTypeface(Typeface.create(bold?"sans-serif-medium":"sans-serif",Typeface.NORMAL));return v;
    }
    private void space(LinearLayout parent,int height){parent.addView(new View(this),new LinearLayout.LayoutParams(1,dp(height)));}
    private LinearLayout card(LinearLayout parent){
        LinearLayout v=column();v.setPadding(dp(18),dp(18),dp(18),dp(18));v.setBackground(shape(Color.WHITE,20,BORDER));
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);lp.topMargin=dp(18);parent.addView(v,lp);return v;
    }
    private EditText field(LinearLayout parent,String name,String value){
        TextView title=label(name,12,true,MUTED);LinearLayout.LayoutParams tp=new LinearLayout.LayoutParams(-1,-2);tp.topMargin=dp(13);tp.bottomMargin=dp(7);parent.addView(title,tp);
        EditText edit=new EditText(this);edit.setText(value);edit.setTextSize(16);edit.setTextColor(INK);edit.setHintTextColor(MUTED);
        edit.setTypeface(Typeface.create("sans-serif",Typeface.NORMAL));edit.setPadding(dp(13),dp(12),dp(13),dp(12));
        edit.setBackground(shape(BG,12,BORDER));edit.setMinHeight(dp(50));edit.setSingleLine(!name.equals("Notes"));
        if(name.equals("Quantity")||name.equals("Unit price")||name.equals("Amount")||name.equals("Subtotal")||name.equals("Tax")||name.equals("Total"))
            edit.setInputType(InputType.TYPE_CLASS_NUMBER|InputType.TYPE_NUMBER_FLAG_DECIMAL);
        parent.addView(edit,new LinearLayout.LayoutParams(-1,-2));return edit;
    }
    private Button button(LinearLayout parent,String name,Runnable action){
        Button b=new Button(this);b.setText(name);b.setAllCaps(false);b.setTextSize(15);b.setTextColor(TEAL);
        b.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));b.setElevation(0);b.setStateListAnimator(null);
        b.setBackground(new RippleDrawable(ColorStateList.valueOf(0x1A10685E),shape(Color.WHITE,15,BORDER),null));
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,dp(54));lp.topMargin=dp(10);parent.addView(b,lp);
        b.setOnClickListener(v->action.run());return b;
    }
    private void primary(Button b){b.setTextColor(Color.WHITE);b.setBackground(new RippleDrawable(ColorStateList.valueOf(0x33FFFFFF),shape(TEAL,15,0),null));}
    private class ReceiptArt extends View {
        private final Paint paint=new Paint(3);
        ReceiptArt(){super(MainActivity.this);setContentDescription("Invoice ready for review illustration");}
        private void fill(Canvas c,int color,float l,float t,float r,float b,float radius){paint.setColor(color);paint.setStyle(Paint.Style.FILL);c.drawRoundRect(l,t,r,b,radius,radius,paint);}
        @Override protected void onDraw(Canvas actual){
            super.onDraw(actual);actual.save();actual.scale(getWidth()/340f,getHeight()/178f);Canvas c=actual;
            fill(c,0xFFE8F0EC,0,0,340,178,24);
            paint.setColor(0xFFD5E5DD);c.drawCircle(290,28,68,paint);c.drawCircle(34,172,45,paint);
            c.save();c.rotate(-8,167,90);fill(c,0x180F423B,106,23,239,168,12);fill(c,Color.WHITE,100,16,233,159,12);
            fill(c,TEAL,115,32,141,57,7);paint.setColor(INK);paint.setTextSize(11);paint.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));c.drawText("INVOICE",151,48,paint);
            fill(c,0xFFDFE7E3,115,73,216,77,2);fill(c,0xFFDFE7E3,115,87,199,91,2);fill(c,0xFFDFE7E3,115,101,209,105,2);
            fill(c,0xFFE8F3EF,113,119,218,143,6);paint.setColor(TEAL);paint.setTextSize(10);c.drawText("Ready to review",124,135,paint);c.restore();
            fill(c,TEAL,233,104,280,151,23);paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(3);paint.setStrokeCap(Paint.Cap.ROUND);paint.setColor(Color.WHITE);
            Path check=new Path();check.moveTo(246,127);check.lineTo(253,134);check.lineTo(267,119);c.drawPath(check,paint);paint.setStyle(Paint.Style.FILL);actual.restore();
        }
    }
    private void updateButtons() {
        camera.setEnabled(!busy && draft == null); upload.setEnabled(!busy && draft == null);
        submit.setEnabled(!busy && draft != null); cancel.setEnabled(!busy && draft != null); endpoint.setEnabled(!busy);
        enableTree(fields, !busy);
        capturePanel.setVisibility(draft==null?View.VISIBLE:View.GONE);
        actions.setVisibility(draft==null?View.GONE:View.VISIBLE);
        progress.setVisibility(busy?View.VISIBLE:View.GONE);
        camera.setAlpha(busy?.5f:1f);upload.setAlpha(busy?.5f:1f);submit.setAlpha(busy?.5f:1f);
        stage.setText(draft==null?"01  CAPTURE    /    02  REVIEW    /    03  SAVE":"01  CAPTURE    /    02  REVIEW  •    /    03  SAVE");
    }
    private void enableTree(android.view.View view, boolean enabled) {
        view.setEnabled(enabled);
        if (view instanceof android.view.ViewGroup) {
            android.view.ViewGroup group = (android.view.ViewGroup)view;
            for (int i=0;i<group.getChildCount();i++) enableTree(group.getChildAt(i), enabled);
        }
    }
    private String baseUrl() throws Exception {
        String url = endpoint.getText().toString().trim().replaceAll("/+$", "");
        URL parsed = new URL(url);
        if (!parsed.getProtocol().equals("https") && !parsed.getProtocol().equals("http")) throw new Exception("Use an HTTP or HTTPS API URL");
        getPreferences(0).edit().putString("endpoint", url).apply(); return url;
    }
    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request,result,data);
        if (result != RESULT_OK) return;
        Uri uri = request == 1 ? photoUri : data == null ? null : data.getData();
        if (uri == null) return;
        String name = "receipt.jpg";
        if (request == 2) {
            try (Cursor cursor = getContentResolver().query(uri, null, null, null, null)) {
                if (cursor != null && cursor.moveToFirst()) name = cursor.getString(cursor.getColumnIndexOrThrow(OpenableColumns.DISPLAY_NAME));
            }
        }
        final String filename = name;
        final String base;
        try { base = baseUrl(); } catch(Exception e) { status.setText(e.getMessage()); return; }
        runTask("Extracting with Gemini…", () -> {
            byte[] content;
            try (InputStream in = getContentResolver().openInputStream(uri); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                byte[] buffer = new byte[8192]; int n;
                while ((n = in.read(buffer)) != -1) { out.write(buffer,0,n); if (out.size()>15*1024*1024) throw new IOException("Maximum file size is 15 MB"); }
                content=out.toByteArray();
            }
            String boundary = "Optima" + UUID.randomUUID();
            ByteArrayOutputStream body = new ByteArrayOutputStream();
            String safeName = filename.replaceAll("[^a-zA-Z0-9._-]", "_");
            body.write(("--"+boundary+"\r\nContent-Disposition: form-data; name=\"file\"; filename=\""+safeName+"\"\r\nContent-Type: application/octet-stream\r\n\r\n").getBytes(StandardCharsets.UTF_8));
            body.write(content); body.write(("\r\n--"+boundary+"--\r\n").getBytes(StandardCharsets.UTF_8));
            JSONObject extracted = new JSONObject(http(base+"/extract", body.toByteArray(), "multipart/form-data; boundary="+boundary, null));
            runOnUiThread(() -> { draft=extracted; requestKey=UUID.randomUUID().toString(); render(); status.setText("Review all fields and line items before submitting."); });
        });
    }
    private void render() {
        fields.removeAllViews();inputs.clear();itemInputs.clear();
        space(fields,22);fields.addView(label("Make it yours.",30,true,INK));space(fields,8);
        fields.addView(label("Review the details, then save with confidence.",14,false,MUTED));
        LinearLayout details=card(fields);details.addView(label("Invoice details",18,true,INK));
        String[] keys={"vendor","invoice_number","invoice_date","currency"};
        String[] names={"Supplier","Invoice number","Invoice date (YYYY-MM-DD)","Currency"};
        for(int i=0;i<keys.length;i++)inputs.put(keys[i],field(details,names[i],draft.isNull(keys[i])?"":draft.optString(keys[i],"")));
        LinearLayout totals=card(fields);totals.addView(label("Amounts",18,true,INK));
        for(String key:new String[]{"subtotal","tax","total"})inputs.put(key,field(totals,key.substring(0,1).toUpperCase(Locale.ROOT)+key.substring(1),draft.optString(key,"0")));
        space(fields,24);fields.addView(label("Line items",22,true,INK));
        itemContainer=column();fields.addView(itemContainer);
        JSONArray items=draft.optJSONArray("items");
        if(items!=null)for(int i=0;i<items.length();i++)addItem(items.optJSONObject(i));
        button(fields,"+  Add another item",()->addItem(new JSONObject()));
        LinearLayout notes=card(fields);notes.addView(label("Anything to note?",18,true,INK));
        inputs.put("notes",field(notes,"Notes",draft.optString("notes","")));
        space(fields,12);fields.addView(label("Amounts stay as printed. Check them against your original invoice.",12,false,MUTED));
        updateButtons();
    }
    private void addItem(JSONObject item) {
        if(item==null)item=new JSONObject();
        LinearLayout row=card(itemContainer);row.addView(label("Invoice item",15,true,INK));
        Map<String,EditText> values=new LinkedHashMap<>();itemInputs.add(values);
        String[] keys={"description","quantity","unit_price","amount"};
        String[] names={"Description","Quantity","Unit price","Amount"};
        for(int i=0;i<keys.length;i++)values.put(keys[i],field(row,names[i],item.optString(keys[i],keys[i].equals("quantity")?"1":keys[i].equals("description")?"":"0")));
        Button remove=button(row,"Remove item",()->{itemInputs.remove(values);itemContainer.removeView(row);});remove.setTextColor(0xFF9B4848);
    }
    private JSONObject collect() throws Exception {
        JSONObject invoice = new JSONObject();
        for (Map.Entry<String,EditText> entry : inputs.entrySet()) {
            String value=entry.getValue().getText().toString().trim();
            invoice.put(entry.getKey(),entry.getKey().equals("invoice_date") && value.isEmpty()?JSONObject.NULL:value);
        }
        JSONArray items=new JSONArray();
        for (Map<String,EditText> row:itemInputs) {
            JSONObject item=new JSONObject();
            for (Map.Entry<String,EditText> e:row.entrySet()) item.put(e.getKey(),e.getValue().getText().toString().trim());
            items.put(item);
        }
        invoice.put("items",items); return invoice;
    }
    private void submitInvoice() {
        try {
            JSONObject invoice=collect(); String base=baseUrl();
            draft=invoice;
            runTask("Saving confirmed invoice…", () -> {
                JSONObject saved=new JSONObject(http(base+"/invoices",invoice.toString().getBytes(StandardCharsets.UTF_8),"application/json",requestKey));
                runOnUiThread(() -> { clearDraft(); status.setText("Saved invoice: "+saved.optString("id")); });
            });
        } catch(Exception e) { status.setText("Check invoice fields: "+e.getMessage()); }
    }
    private void clearDraft() { draft=null; fields.removeAllViews(); inputs.clear(); itemInputs.clear(); status.setText("Ready for a new invoice"); updateButtons(); }
    private interface Task { void run() throws Exception; }
    private void runTask(String message, Task task) {
        busy=true; status.setText(message); updateButtons();
        new Thread(() -> {
            try { task.run(); } catch(Exception e) { runOnUiThread(() -> status.setText("Request failed: "+e.getMessage())); }
            finally { runOnUiThread(() -> { busy=false; updateButtons(); }); }
        }).start();
    }
    private String http(String url, byte[] body, String type, String key) throws Exception {
        HttpURLConnection connection=(HttpURLConnection)new URL(url).openConnection();
        try {
            connection.setConnectTimeout(15000); connection.setReadTimeout(120000);
            connection.setRequestMethod("POST"); connection.setDoOutput(true);
            connection.setRequestProperty("Content-Type",type);
            if(key!=null) connection.setRequestProperty("Idempotency-Key",key);
            try(OutputStream out=connection.getOutputStream()) { out.write(body); }
            int code=connection.getResponseCode();
            InputStream stream=code<400?connection.getInputStream():connection.getErrorStream();
            String response;
            try(InputStream in=stream) { if (in == null) response="No response";
                else { ByteArrayOutputStream out=new ByteArrayOutputStream(); byte[] buffer=new byte[8192]; int n;
                    while((n=in.read(buffer))!=-1) out.write(buffer,0,n);
                    response=new String(out.toByteArray(),StandardCharsets.UTF_8); } }
            if(code>=400) throw new IOException("HTTP "+code+": "+response);
            return response;
        } finally { connection.disconnect(); }
    }
    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        if(draft!=null) try { out.putString("draft",collect().toString()); out.putString("key",requestKey); } catch(Exception ignored) { }
    }
}
