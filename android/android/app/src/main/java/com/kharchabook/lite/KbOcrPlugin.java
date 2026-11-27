package com.kharchabook.lite;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Rect;
import android.media.ExifInterface;
import android.net.Uri;
import android.os.SystemClock;
import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.google.android.gms.tasks.Task;
import com.google.android.gms.tasks.Tasks;
import com.google.mlkit.vision.common.InputImage;
import com.google.mlkit.vision.text.Text;
import com.google.mlkit.vision.text.TextRecognition;
import com.google.mlkit.vision.text.TextRecognizer;
import com.google.mlkit.vision.text.latin.TextRecognizerOptions;
import java.io.File;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

/**
 * Receipt photo -> recognised words (Android 1.0.15). Google ML Kit text recognition with the model bundled in the
 * app: it runs on the phone, needs no internet and sends nothing anywhere. Only photos inside the app's own private
 * folder (receipts kept by the app) can be read. The words go back to JavaScript (src/core/receipt.js), which turns
 * them into suggestions; nothing is saved or changed here.
 */
@CapacitorPlugin(name = "KbOcr")
public class KbOcrPlugin extends Plugin {
    private static final int MAX_SIDE = 3000;          // plenty for receipt text; keeps memory small on 12+ MP photos
    private final ExecutorService one = Executors.newSingleThreadExecutor();   // one photo at a time

    @PluginMethod
    public void read(PluginCall call) {
        String path = call.getString("path", "");
        final File file;
        try {
            if (path == null || !path.startsWith("file://")) throw new IllegalArgumentException();
            file = new File(Uri.parse(path).getPath()).getCanonicalFile();
            File home = getContext().getFilesDir().getCanonicalFile();
            if (!file.getPath().startsWith(home.getPath() + File.separator) || !file.isFile()) throw new IllegalArgumentException();
        } catch (Exception e) {
            call.reject("Only a receipt photo kept by KharchaBook can be read.");
            return;
        }
        one.execute(() -> {
            long started = SystemClock.elapsedRealtime();
            Bitmap bitmap = null;
            TextRecognizer recognizer = null;
            Task<Text> task = null;
            try {
                BitmapFactory.Options bounds = new BitmapFactory.Options();
                bounds.inJustDecodeBounds = true;
                BitmapFactory.decodeFile(file.getPath(), bounds);
                if (bounds.outWidth <= 0 || bounds.outHeight <= 0) throw new IllegalStateException("not an image");
                BitmapFactory.Options opts = new BitmapFactory.Options();
                opts.inSampleSize = 1;
                while (Math.max(bounds.outWidth, bounds.outHeight) / opts.inSampleSize > MAX_SIDE) opts.inSampleSize *= 2;
                bitmap = BitmapFactory.decodeFile(file.getPath(), opts);
                if (bitmap == null) throw new IllegalStateException("not an image");
                int rotation = 0;
                try {
                    int o = new ExifInterface(file.getPath()).getAttributeInt(ExifInterface.TAG_ORIENTATION, ExifInterface.ORIENTATION_NORMAL);
                    rotation = o == ExifInterface.ORIENTATION_ROTATE_90 ? 90 : o == ExifInterface.ORIENTATION_ROTATE_180 ? 180 : o == ExifInterface.ORIENTATION_ROTATE_270 ? 270 : 0;
                } catch (Exception ignored) { }
                recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS);
                task = recognizer.process(InputImage.fromBitmap(bitmap, rotation));
                Text text = Tasks.await(task, 40, TimeUnit.SECONDS);
                JSArray words = new JSArray();
                for (Text.TextBlock block : text.getTextBlocks()) {
                    for (Text.Line line : block.getLines()) {
                        for (Text.Element element : line.getElements()) {
                            Rect r = element.getBoundingBox();
                            if (r == null || element.getText() == null) continue;
                            JSObject w = new JSObject();
                            w.put("t", element.getText());
                            w.put("x", r.left);
                            w.put("y", r.top);
                            w.put("w", r.width());
                            w.put("h", r.height());
                            words.put(w);
                        }
                    }
                }
                JSObject out = new JSObject();
                out.put("words", words);
                out.put("ms", SystemClock.elapsedRealtime() - started);
                call.resolve(out);
            } catch (Throwable e) {
                call.reject("This photo could not be read.");
            } finally {
                final TextRecognizer usedRecognizer = recognizer;
                final Bitmap usedBitmap = bitmap;
                Runnable release = () -> { if (usedRecognizer != null) usedRecognizer.close(); if (usedBitmap != null) usedBitmap.recycle(); };
                // 1.0.17: if reading timed out, ML Kit may still be using the picture; free it only after that work ends.
                if (task != null && !task.isComplete()) task.addOnCompleteListener(done -> release.run());
                else release.run();
            }
        });
    }
}
