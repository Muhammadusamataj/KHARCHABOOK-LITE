package com.kharchabook.lite;

import android.os.Bundle;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(KbUpdatePlugin.class);
        registerPlugin(KbPairingPlugin.class);
        super.onCreate(savedInstanceState);
    }
}
