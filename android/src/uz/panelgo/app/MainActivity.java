package uz.panelgo.app;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.net.Uri;
import android.net.wifi.WifiManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.webkit.CookieManager;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

/**
 * PanelGo telefon ilovasi: kompyuterdagi PanelGo agentining sahifasini to'liq ekranda ko'rsatadi.
 * Kompyuter IP manzili o'zgarsa, uni uydagi tarmoqdan o'zi qidirib topadi.
 */
public class MainActivity extends Activity {
    static final String PREFS = "panelgo";
    private static final int DEFAULT_PORT = 8800;

    private final Handler ui = new Handler(Looper.getMainLooper());
    private SharedPreferences prefs;
    private WebView web;
    private LinearLayout overlay;
    private TextView status;
    private LinearLayout setup;
    private EditText address;
    private volatile boolean searching = false;
    private boolean pageOk = false;
    private boolean pageFailed = false;

    // ------------------------------------------------------------ hayot sikli
    @Override
    protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        buildUi();
        readIntent(getIntent());
        start();
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        if (readIntent(intent)) start();
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) immersive();
    }

    @Override
    public void onBackPressed() {
        if (setup.getVisibility() == View.VISIBLE && !token().isEmpty()) {
            setup.setVisibility(View.GONE);
            start();
        } else {
            moveTaskToBack(true);
        }
    }

    private void immersive() {
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN
                        | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                        | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);
    }

    // ------------------------------------------------------------ interfeys
    private void buildUi() {
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.parseColor("#06080b"));

        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setCacheMode(WebSettings.LOAD_NO_CACHE);
        CookieManager.getInstance().setAcceptCookie(true);
        web.setBackgroundColor(Color.parseColor("#06080b"));
        web.setWebViewClient(new Client());
        root.addView(web, new FrameLayout.LayoutParams(-1, -1));

        // ulanish holati
        overlay = column();
        overlay.setBackgroundColor(Color.parseColor("#06080b"));
        TextView logo = text("PanelGo", 34, "#eef2f6");
        status = text("", 18, "#8a94a3");
        Button change = button("Manzilni o'zgartirish");
        change.setOnClickListener(v -> showSetup());
        overlay.addView(logo);
        overlay.addView(status);
        overlay.addView(change);
        root.addView(overlay, new FrameLayout.LayoutParams(-1, -1));

        // birinchi sozlash
        setup = column();
        setup.setBackgroundColor(Color.parseColor("#06080b"));
        setup.addView(text("PanelGo'ni ulash", 30, "#eef2f6"));
        setup.addView(text("Kompyuterdagi link.txt faylidagi manzilni kiriting:", 18, "#8a94a3"));
        address = new EditText(this);
        address.setSingleLine(true);
        address.setTextColor(Color.WHITE);
        address.setHintTextColor(Color.parseColor("#55606e"));
        address.setHint("10.70.248.136:8800/?k=…");
        address.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        address.setImeOptions(EditorInfo.IME_ACTION_GO);
        address.setOnEditorActionListener((v, id, ev) -> { saveAddress(); return true; });
        setup.addView(address, new LinearLayout.LayoutParams(dp(520), -2));
        Button ok = button("Ulash");
        ok.setOnClickListener(v -> saveAddress());
        setup.addView(ok);
        setup.setVisibility(View.GONE);
        root.addView(setup, new FrameLayout.LayoutParams(-1, -1));

        setContentView(root);
        immersive();
    }

    private LinearLayout column() {
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(LinearLayout.VERTICAL);
        l.setGravity(Gravity.CENTER);
        l.setPadding(dp(24), dp(24), dp(24), dp(24));
        return l;
    }

    private TextView text(String t, int sp, String color) {
        TextView v = new TextView(this);
        v.setText(t);
        v.setTextSize(sp);
        v.setTextColor(Color.parseColor(color));
        v.setGravity(Gravity.CENTER);
        v.setPadding(0, dp(6), 0, dp(6));
        return v;
    }

    private Button button(String t) {
        Button b = new Button(this);
        b.setText(t);
        b.setAllCaps(false);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(12);
        b.setLayoutParams(lp);
        return b;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    private void showStatus(String msg) {
        status.setText(msg);
        overlay.setVisibility(View.VISIBLE);
    }

    private void showSetup() {
        String h = host();
        address.setText(h.isEmpty() ? "" : h + "/?k=" + token());
        setup.setVisibility(View.VISIBLE);
        overlay.setVisibility(View.GONE);
    }

    // ------------------------------------------------------------ manzil va kalit
    private String host() { return prefs.getString("host", ""); }
    private String token() { return prefs.getString("token", ""); }

    /** "10.0.0.5:8800/?k=XYZ" yoki "http://10.0.0.5:8800/?k=XYZ" ko'rinishidagi manzilni saqlaydi. */
    private boolean parseAndSave(String raw) {
        if (raw == null) return false;
        raw = raw.trim();
        if (raw.isEmpty()) return false;
        if (!raw.startsWith("http")) raw = "http://" + raw;
        Uri u = Uri.parse(raw);
        String k = u.getQueryParameter("k");
        if (u.getHost() == null || !isPrivate(u.getHost())) return false;
        int port = u.getPort() > 0 ? u.getPort() : DEFAULT_PORT;
        SharedPreferences.Editor e = prefs.edit().putString("host", u.getHost() + ":" + port);
        if (k != null && !k.isEmpty()) e.putString("token", k);
        e.apply();
        return true;
    }

    private boolean readIntent(Intent i) {
        if (i == null) return false;
        String url = i.getStringExtra("url");
        if (url == null && i.getData() != null) url = i.getData().toString();
        return url != null && parseAndSave(url);
    }

    private void saveAddress() {
        if (parseAndSave(address.getText().toString()) && !token().isEmpty()) {
            setup.setVisibility(View.GONE);
            start();
        } else {
            address.setError("Manzil to'liq emas: IP, port va ?k= kaliti kerak");
        }
    }

    private void start() {
        if (token().isEmpty()) { showSetup(); return; }
        // Avval kompyuter javob berayotganini tekshiramiz (saqlangan manzil, keyin tarmoq bo'ylab)
        discover();
    }

    private void load() {
        pageOk = false;
        pageFailed = false;
        showStatus("Ulanmoqda: " + host());
        web.loadUrl("http://" + host() + "/?k=" + Uri.encode(token()));
    }

    // ------------------------------------------------------------ sahifa
    private class Client extends WebViewClient {
        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            // Uydagi tarmoqdan tashqariga chiqmaymiz
            String h = request.getUrl().getHost();
            return h == null || !isPrivate(h);
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            if (!pageOk && !pageFailed && url != null && url.startsWith("http")) {
                pageOk = true;
                overlay.setVisibility(View.GONE);
            }
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
            if (request.isForMainFrame()) {
                pageOk = false;
                pageFailed = true;
                view.loadUrl("about:blank");
                discover();
            }
        }
    }

    // ------------------------------------------------------------ kompyuterni qidirish
    private void discover() {
        if (searching) return;
        searching = true;
        showStatus("Kompyuter qidirilmoqda…");
        new Thread(() -> {
            String found = findAgent();
            searching = false;
            ui.post(() -> {
                if (found != null) {
                    prefs.edit().putString("host", found).apply();
                    load();
                } else {
                    showStatus("Kompyuter topilmadi. PanelGo agenti ishlab turganini va telefon shu Wi-Fi'da ekanini tekshiring.\nQayta urinish 10 soniyadan keyin…");
                    ui.postDelayed(this::discover, 10_000);
                }
            });
        }, "panelgo-discover").start();
    }

    private String findAgent() {
        int port = DEFAULT_PORT;
        String saved = host();
        if (!saved.isEmpty()) {
            int c = saved.lastIndexOf(':');
            try { port = Integer.parseInt(saved.substring(c + 1)); } catch (Exception ignored) { }
            if (ping(saved, 1500)) return saved;
        }
        // 1) telefon tarmoqda yaqinda ko'rgan qurilmalar (ARP jadvali) - odatda bir zumda topiladi
        final int p = port;
        for (String ip : arpNeighbours()) {
            String h = ip + ":" + p;
            if (ping(h, 1500)) return h;
        }
        // 2) butun /24 tarmoq; eski telefonlar ko'p parallel ulanishni ko'tarmaydi, shuning uchun 12 ta oqim
        WifiManager wm = (WifiManager) getApplicationContext().getSystemService(Context.WIFI_SERVICE);
        int ip = wm == null ? 0 : wm.getConnectionInfo().getIpAddress();
        if (ip == 0) return null;
        String prefix = (ip & 0xff) + "." + ((ip >> 8) & 0xff) + "." + ((ip >> 16) & 0xff) + ".";
        int self = (ip >> 24) & 0xff;
        AtomicReference<String> hit = new AtomicReference<>();
        ExecutorService pool = Executors.newFixedThreadPool(12);
        for (int i = 1; i < 255; i++) {
            if (i == self) continue;
            final String h = prefix + i + ":" + p;
            pool.execute(() -> { if (hit.get() == null && ping(h, 1500)) hit.compareAndSet(null, h); });
        }
        pool.shutdown();
        try {
            for (int w = 0; w < 90 && hit.get() == null && !pool.isTerminated(); w++) pool.awaitTermination(500, TimeUnit.MILLISECONDS);
        } catch (InterruptedException ignored) { }
        pool.shutdownNow();
        return hit.get();
    }

    /** /proc/net/arp dagi xususiy tarmoq manzillari (Android 9 gacha o'qish mumkin). */
    private static java.util.List<String> arpNeighbours() {
        java.util.List<String> out = new java.util.ArrayList<>();
        try (java.io.BufferedReader r = new java.io.BufferedReader(new java.io.FileReader("/proc/net/arp"))) {
            String line = r.readLine();
            while ((line = r.readLine()) != null) {
                String[] f = line.trim().split("\\s+");
                if (f.length >= 4 && !"00:00:00:00:00:00".equals(f[3]) && isPrivate(f[0])) out.add(f[0]);
            }
        } catch (Exception ignored) { }
        return out;
    }

    private static boolean ping(String hostPort, int timeoutMs) {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL("http://" + hostPort + "/pg-ping").openConnection();
            c.setConnectTimeout(timeoutMs);
            c.setReadTimeout(timeoutMs);
            if (c.getResponseCode() != 200) return false;
            byte[] buf = new byte[16];
            InputStream in = c.getInputStream();
            int n = in.read(buf);
            return n > 0 && new String(buf, 0, n, "UTF-8").startsWith("PanelGo");
        } catch (Exception e) {
            return false;
        } finally {
            if (c != null) c.disconnect();
        }
    }

    static boolean isPrivate(String h) {
        if (h.equals("localhost") || h.startsWith("127.") || h.startsWith("10.") || h.startsWith("192.168.")) return true;
        if (h.startsWith("172.")) {
            try {
                int b = Integer.parseInt(h.split("\\.")[1]);
                return b >= 16 && b <= 31;
            } catch (Exception e) {
                return false;
            }
        }
        return false;
    }
}
