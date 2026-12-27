package com.kharchabook.lite;

import android.content.Intent;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.content.pm.Signature;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import androidx.core.content.FileProvider;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import android.util.Base64;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.OutputStream;
import java.io.InputStream;
import java.net.URL;
import javax.net.ssl.HttpsURLConnection;
import java.security.MessageDigest;

/**
 * Software Updates helper. It only reads package facts and opens Android's normal install
 * confirmation for an APK the app has already verified. Nothing is installed silently.
 */
@CapacitorPlugin(name = "KbUpdate")
public class KbUpdatePlugin extends Plugin {

    private static String sha256(byte[] data) throws Exception {
        byte[] d = MessageDigest.getInstance("SHA-256").digest(data);
        StringBuilder sb = new StringBuilder();
        for (byte b : d) sb.append(String.format("%02x", b));
        return sb.toString();
    }

    @SuppressWarnings("deprecation")
    private static String certOf(PackageInfo info) {
        try {
            Signature[] sigs = null;
            if (Build.VERSION.SDK_INT >= 28 && info.signingInfo != null) {
                sigs = info.signingInfo.hasMultipleSigners() ? info.signingInfo.getApkContentsSigners() : info.signingInfo.getSigningCertificateHistory();
            }
            if ((sigs == null || sigs.length == 0) && info.signatures != null) sigs = info.signatures;
            if (sigs == null || sigs.length == 0) return null;
            return sha256(sigs[0].toByteArray());
        } catch (Exception e) {
            return null;
        }
    }

    @SuppressWarnings("deprecation")
    private JSObject describe(PackageInfo info) {
        JSObject o = new JSObject();
        o.put("packageName", info.packageName);
        o.put("versionName", info.versionName);
        o.put("versionCode", Build.VERSION.SDK_INT >= 28 ? info.getLongVersionCode() : info.versionCode);
        String cert = certOf(info);
        o.put("certSha256", cert == null ? JSObject.NULL : cert);
        return o;
    }

    private File fileOf(String path) {
        if (path == null) return null;
        if (path.startsWith("file://")) path = Uri.parse(path).getPath();
        return new File(path);
    }

    @SuppressWarnings("deprecation")
    @PluginMethod
    public void getHttpsAsset(PluginCall call) {
        String address = call.getString("url");
        Integer limit = call.getInt("maxBytes");
        if (address == null || limit == null || limit <= 0 || limit > 128 * 1024 * 1024) {
            call.reject("Invalid update download.");
            return;
        }
        new Thread(() -> {
            try {
                URL url = new URL(address);
                long deadline = System.nanoTime() + 120_000_000_000L;
                for (int hops = 0; hops < 6; hops++) {
                    if (!"https".equals(url.getProtocol()) || url.getHost().isEmpty() || url.getUserInfo() != null)
                        throw new IllegalArgumentException("Update downloads require HTTPS.");
                    HttpsURLConnection connection = (HttpsURLConnection) url.openConnection();
                    try {
                        connection.setInstanceFollowRedirects(false);
                        connection.setConnectTimeout(10000);
                        connection.setReadTimeout(15000);
                        int status = connection.getResponseCode();
                        if (status >= 300 && status < 400) {
                            String target = connection.getHeaderField("Location");
                            if (target == null) throw new IllegalArgumentException("Update redirect is missing its address.");
                            url = new URL(url, target);
                            continue;
                        }
                        if (status != 200) throw new IllegalArgumentException("Update asset was unavailable (HTTP " + status + ").");
                        if (connection.getContentLengthLong() > limit) throw new IllegalArgumentException("Update file is too large.");
                        try (InputStream in = connection.getInputStream(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                            byte[] buffer = new byte[65536];
                            int count;
                            while ((count = in.read(buffer)) != -1) {
                                if (System.nanoTime() > deadline) throw new IllegalArgumentException("Update download took too long.");
                                if (count > limit - out.size()) throw new IllegalArgumentException("Update file is too large.");
                                out.write(buffer, 0, count);
                            }
                            JSObject result = new JSObject();
                            result.put("data", Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP));
                            call.resolve(result);
                            return;
                        }
                    } finally {
                        connection.disconnect();
                    }
                }
                call.reject("Too many update redirects.");
            } catch (Exception e) {
                call.reject("Could not download the update: " + e.getMessage());
            }
        }, "kharchabook-update-download").start();
    }

    private static String hex(byte[] d) {
        StringBuilder sb = new StringBuilder();
        for (byte b : d) sb.append(String.format("%02x", b));
        return sb.toString();
    }

    private File updateDir() throws Exception {
        File dir = new File(getContext().getCacheDir(), "update").getCanonicalFile();
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IllegalStateException("Could not prepare the update folder.");
        return dir;
    }

    /**
     * Streams a large update file straight to the app cache and hashes it on the way, so the APK
     * is never held in memory or passed through the JavaScript bridge (a 44 MB APK as Base64
     * text exhausted the 256 MB heap on a real phone in 1.0.10). Returns only size and SHA-256;
     * the caller compares them with the signed manifest before anything else happens.
     */
    @SuppressWarnings("deprecation")
    @PluginMethod
    public void downloadHttpsFile(PluginCall call) {
        String address = call.getString("url"), name = call.getString("name");
        Integer limit = call.getInt("maxBytes");
        if (address == null || limit == null || limit <= 0 || limit > 128 * 1024 * 1024 || name == null || !name.matches("[\\w.\\-]+\\.apk")) {
            call.reject("Invalid update download.");
            return;
        }
        new Thread(() -> {
            File part = null;
            try {
                File dir = updateDir(), target = new File(dir, name);
                part = new File(dir, name + ".part");
                URL url = new URL(address);
                long deadline = System.nanoTime() + 600_000_000_000L;
                for (int hops = 0; hops < 6; hops++) {
                    if (!"https".equals(url.getProtocol()) || url.getHost().isEmpty() || url.getUserInfo() != null)
                        throw new IllegalArgumentException("Update downloads require HTTPS.");
                    HttpsURLConnection connection = (HttpsURLConnection) url.openConnection();
                    try {
                        connection.setInstanceFollowRedirects(false);
                        connection.setConnectTimeout(10000);
                        connection.setReadTimeout(30000);
                        int status = connection.getResponseCode();
                        if (status >= 300 && status < 400) {
                            String next = connection.getHeaderField("Location");
                            if (next == null) throw new IllegalArgumentException("Update redirect is missing its address.");
                            url = new URL(url, next);
                            continue;
                        }
                        if (status != 200) throw new IllegalArgumentException("Update asset was unavailable (HTTP " + status + ").");
                        if (connection.getContentLengthLong() > limit) throw new IllegalArgumentException("Update file is too large.");
                        MessageDigest digest = MessageDigest.getInstance("SHA-256");
                        long size = 0;
                        try (InputStream in = connection.getInputStream(); OutputStream out = new FileOutputStream(part)) {
                            byte[] buffer = new byte[65536];
                            int count;
                            while ((count = in.read(buffer)) != -1) {
                                if (System.nanoTime() > deadline) throw new IllegalArgumentException("Update download took too long.");
                                if (count > limit - size) throw new IllegalArgumentException("Update file is too large.");
                                out.write(buffer, 0, count);
                                digest.update(buffer, 0, count);
                                size += count;
                            }
                        }
                        if (target.exists() && !target.delete()) throw new IllegalStateException("Could not replace an older update file.");
                        if (!part.renameTo(target)) throw new IllegalStateException("Could not save the update file.");
                        JSObject result = new JSObject();
                        result.put("path", target.getAbsolutePath());
                        result.put("size", size);
                        result.put("sha256", hex(digest.digest()));
                        call.resolve(result);
                        return;
                    } finally {
                        connection.disconnect();
                    }
                }
                call.reject("Too many update redirects.");
            } catch (Exception e) {
                if (part != null) part.delete();
                call.reject("Could not download the update: " + e.getMessage());
            }
        }, "kharchabook-update-file").start();
    }

    /** Size and SHA-256 of a file in the update cache folder, read in small blocks. */
    @PluginMethod
    public void fileFacts(PluginCall call) {
        new Thread(() -> {
            try {
                File f = fileOf(call.getString("path"));
                if (f == null || !f.isFile() || !updateDir().equals(f.getCanonicalFile().getParentFile())) { call.reject("Update file not found."); return; }
                MessageDigest digest = MessageDigest.getInstance("SHA-256");
                long size = 0;
                try (InputStream in = new FileInputStream(f)) {
                    byte[] buffer = new byte[65536];
                    int count;
                    while ((count = in.read(buffer)) != -1) { digest.update(buffer, 0, count); size += count; }
                }
                JSObject result = new JSObject();
                result.put("size", size);
                result.put("sha256", hex(digest.digest()));
                call.resolve(result);
            } catch (Exception e) {
                call.reject("Could not read the update file.", e);
            }
        }, "kharchabook-update-hash").start();
    }

    @PluginMethod
    public void selfInfo(PluginCall call) {
        try {
            PackageManager pm = getContext().getPackageManager();
            int flags = Build.VERSION.SDK_INT >= 28 ? PackageManager.GET_SIGNING_CERTIFICATES : PackageManager.GET_SIGNATURES;
            call.resolve(describe(pm.getPackageInfo(getContext().getPackageName(), flags)));
        } catch (Exception e) {
            call.reject("Could not read this app's details.", e);
        }
    }

    @SuppressWarnings("deprecation")
    @PluginMethod
    public void apkInfo(PluginCall call) {
        try {
            File f = fileOf(call.getString("path"));
            File updateDir = new File(getContext().getCacheDir(), "update").getCanonicalFile();
            if (f == null || !f.isFile() || !updateDir.equals(f.getCanonicalFile().getParentFile())) { call.reject("Update file not found."); return; }
            PackageManager pm = getContext().getPackageManager();
            PackageInfo info = null;
            if (Build.VERSION.SDK_INT >= 28) info = pm.getPackageArchiveInfo(f.getAbsolutePath(), PackageManager.GET_SIGNING_CERTIFICATES);
            if (info == null || certOf(info) == null) {
                PackageInfo old = pm.getPackageArchiveInfo(f.getAbsolutePath(), PackageManager.GET_SIGNATURES);
                if (old != null && (info == null || certOf(old) != null)) info = old;
            }
            if (info == null) { call.reject("This file is not a valid Android app package."); return; }
            call.resolve(describe(info));
        } catch (Exception e) {
            call.reject("Could not read the update package.", e);
        }
    }

    @PluginMethod
    public void canInstall(PluginCall call) {
        JSObject o = new JSObject();
        o.put("allowed", getContext().getPackageManager().canRequestPackageInstalls());
        call.resolve(o);
    }

    @PluginMethod
    public void openInstallPermission(PluginCall call) {
        Intent i = new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + getContext().getPackageName()));
        i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        getContext().startActivity(i);
        call.resolve();
    }

    @PluginMethod
    public void openPreview(PluginCall call) {
        try {
            File file = fileOf(call.getString("path"));
            File preview = new File(getContext().getCacheDir(), "pc-preview").getCanonicalFile();
            String mime = call.getString("mime");
            if (file == null || !file.isFile() || !preview.equals(file.getCanonicalFile().getParentFile()) ||
                mime == null || !(mime.startsWith("image/") || mime.equals("application/pdf") ||
                                  mime.startsWith("application/vnd.openxmlformats-officedocument."))) {
                call.reject("Unsupported or unavailable preview.");
                return;
            }
            Uri uri = FileProvider.getUriForFile(getContext(), getContext().getPackageName() + ".fileprovider", file);
            Intent intent = new Intent(Intent.ACTION_VIEW);
            intent.setDataAndType(uri, mime);
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
            getContext().startActivity(intent);
            call.resolve();
        } catch (Exception e) {
            call.reject("No application could open this file.", e);
        }
    }

    /** 2.9.x: send a file the app just made (a PDF of a supplier's hisaab, a register or a page) through the Android
     *  share menu, where WhatsApp is. Only files in the app's own cache folder "share-out" can be sent. */
    @PluginMethod
    public void share(PluginCall call) {
        try {
            File file = fileOf(call.getString("path"));
            File out = new File(getContext().getCacheDir(), "share-out").getCanonicalFile();
            String mime = call.getString("mime");
            if (file == null || !file.isFile() || !out.equals(file.getCanonicalFile().getParentFile()) ||
                mime == null || !(mime.equals("application/pdf") || mime.equals("text/plain") ||
                                  mime.startsWith("application/vnd.openxmlformats-officedocument."))) {
                call.reject("This file cannot be shared.");
                return;
            }
            Uri uri = FileProvider.getUriForFile(getContext(), getContext().getPackageName() + ".fileprovider", file);
            Intent send = new Intent(Intent.ACTION_SEND);
            send.setType(mime);
            send.putExtra(Intent.EXTRA_STREAM, uri);
            String text = call.getString("text");
            if (text != null && !text.isEmpty()) send.putExtra(Intent.EXTRA_TEXT, text.length() > 2000 ? text.substring(0, 2000) : text);
            String title = call.getString("title");
            if (title != null && !title.isEmpty()) send.putExtra(Intent.EXTRA_SUBJECT, title.length() > 120 ? title.substring(0, 120) : title);
            send.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            Intent chooser = Intent.createChooser(send, "Send");
            chooser.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
            getContext().startActivity(chooser);
            call.resolve();
        } catch (Exception e) {
            call.reject("No application could send this file.", e);
        }
    }

    @PluginMethod
    public void install(PluginCall call) {
        try {
            File f = fileOf(call.getString("path"));
            File updateDir = new File(getContext().getCacheDir(), "update").getCanonicalFile();
            if (f == null || !f.isFile() || !updateDir.equals(f.getCanonicalFile().getParentFile())) { call.reject("Update file not found."); return; }
            Uri uri = FileProvider.getUriForFile(getContext(), getContext().getPackageName() + ".fileprovider", f);
            Intent i = new Intent(Intent.ACTION_VIEW);
            i.setDataAndType(uri, "application/vnd.android.package-archive");
            i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_ACTIVITY_NEW_TASK);
            getContext().startActivity(i);
            call.resolve();
        } catch (Exception e) {
            call.reject("Android could not open the installer.", e);
        }
    }
}
