package com.kharchabook.lite;

import android.content.pm.ApplicationInfo;
import android.os.Bundle;
import android.webkit.WebView;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        // USB/WebView test harness only: the flag is absent in every release build.
        WebView.setWebContentsDebuggingEnabled((getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0);
        registerPlugin(KbUpdatePlugin.class);
        registerPlugin(KbPairingPlugin.class);
        registerPlugin(KbOcrPlugin.class);
        super.onCreate(savedInstanceState);
    }
}
