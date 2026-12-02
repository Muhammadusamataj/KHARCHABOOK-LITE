package com.kharchabook.lite;

import android.net.ConnectivityManager;
import android.net.LinkAddress;
import android.net.LinkProperties;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.os.SystemClock;
import com.getcapacitor.JSArray;
import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.HttpURLConnection;
import java.net.Proxy;
import java.net.URL;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.json.JSONObject;

@CapacitorPlugin(name = "KbPairing")
public class KbPairingPlugin extends Plugin {
    private static final int DISCOVERY_PORT = 8766;
    private static final int[] DEFAULT_HTTP_PORTS = {8765, 8766, 8767};
    private static final byte[] QUERY = "KharchaBook PIN discovery v1".getBytes(StandardCharsets.US_ASCII);

    @PluginMethod
    public void discover(PluginCall call) {
                new Thread(() -> {
            try {
                call.resolve(new JSObject().put("computers", new JSArray(discoverComputers().toArray())));
            } catch (Exception e) {
                call.reject("Could not find the computer. Check that both devices are on the same Wi-Fi.");
            }
        }, "kharchabook-pin-discover").start();
    }

    /** Ordinary LAN discovery: find the paired computer on the phone's current Wi-Fi subnet. */
    @PluginMethod
    public void discoverLan(PluginCall call) {
        new Thread(() -> {
            try {
                call.resolve(new JSObject().put("computers", new JSArray(discoverLanComputers().toArray())));
            } catch (Exception e) {
                call.reject("Could not find the computer on this Wi-Fi.");
            }
        }, "kharchabook-lan-discover").start();
    }

    private Set<String> discoverLanComputers() throws Exception {
        ConnectivityManager manager = getContext().getSystemService(ConnectivityManager.class);
        Set<String> found = new LinkedHashSet<>();
        for (Network network : manager.getAllNetworks()) {
            NetworkCapabilities capabilities = manager.getNetworkCapabilities(network);
            LinkProperties properties = manager.getLinkProperties(network);
            if (capabilities == null || !capabilities.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) || properties == null) continue;
            found.addAll(discoverOverHttp(network, properties, false));
        }
        return found;
    }

    private Set<String> discoverComputers() throws Exception {
        ConnectivityManager manager = getContext().getSystemService(ConnectivityManager.class);
        Set<String> found = new LinkedHashSet<>();
        for (Network network : manager.getAllNetworks()) {
            NetworkCapabilities capabilities = manager.getNetworkCapabilities(network);
            LinkProperties properties = manager.getLinkProperties(network);
            if (capabilities == null || !capabilities.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) || properties == null) continue;
            try {
                found.addAll(discoverBroadcast(network, properties));
            } catch (Exception ignored) {
                // Some networks block broadcasts while allowing the app's HTTP connection.
            }
            if (found.isEmpty()) found.addAll(discoverOverHttp(network, properties, true));
        }
        return found;
    }

    private Set<String> discoverBroadcast(Network network, LinkProperties properties) throws Exception {
        Set<String> found = new LinkedHashSet<>();
        try (DatagramSocket socket = new DatagramSocket()) {
            network.bindSocket(socket);
            socket.setBroadcast(true);
            socket.setSoTimeout(500);
            for (LinkAddress link : properties.getLinkAddresses()) {
                if (!(link.getAddress() instanceof Inet4Address) || link.getPrefixLength() >= 31) continue;
                byte[] broadcast = link.getAddress().getAddress();
                for (int bit = link.getPrefixLength(); bit < 32; bit++) {
                    broadcast[bit / 8] |= (byte) (0x80 >> (bit % 8));
                }
                socket.send(new DatagramPacket(QUERY, QUERY.length, InetAddress.getByAddress(broadcast), DISCOVERY_PORT));
            }
            long deadline = SystemClock.elapsedRealtime() + 1600;
            while (SystemClock.elapsedRealtime() < deadline && found.size() < 8) {
                DatagramPacket packet = new DatagramPacket(new byte[32], 32);
                try { socket.receive(packet); } catch (SocketTimeoutException e) { continue; }
                String reply = new String(packet.getData(), 0, packet.getLength(), StandardCharsets.US_ASCII);
                if (!reply.matches("KBPIN1:[0-9]{1,5}") || packet.getPort() != DISCOVERY_PORT
                    || !(packet.getAddress() instanceof Inet4Address)) continue;
                int port = Integer.parseInt(reply.substring(7));
                if (port > 0 && port <= 65535) found.add("http://" + packet.getAddress().getHostAddress() + ":" + port);
            }
        }
        return found;
    }

    // Query only KharchaBook's usual HTTP ports on the local Wi-Fi subnet.
    private Set<String> discoverOverHttp(Network network, LinkProperties properties, boolean pinOnly) throws InterruptedException {
        List<Callable<String>> checks = new ArrayList<>();
        for (LinkAddress link : properties.getLinkAddresses()) {
            if (!(link.getAddress() instanceof Inet4Address) || link.getPrefixLength() >= 31) continue;
            byte[] ip = link.getAddress().getAddress();
            int host = ip[3] & 255;
            int mask = (255 << (32 - Math.max(24, link.getPrefixLength()))) & 255;
            int first = host & mask, last = first | (255 ^ mask);
            for (int suffix = first + 1; suffix < last; suffix++) {
                if (suffix == host) continue;
                String address = "http://" + (ip[0] & 255) + "." + (ip[1] & 255) + "." + (ip[2] & 255) + "." + suffix + ":";
                for (int port : DEFAULT_HTTP_PORTS) checks.add(() -> checkHttp(network, address + port, pinOnly));
            }
        }
        Set<String> found = new LinkedHashSet<>();
        if (checks.isEmpty()) return found;
        ExecutorService pool = Executors.newFixedThreadPool(48);
        try {
            for (Future<String> check : pool.invokeAll(checks, 8, TimeUnit.SECONDS)) {
                if (check.isCancelled()) continue;
                try {
                    String base = check.get();
                    if (base != null) found.add(base);
                } catch (ExecutionException ignored) {}
            }
        } finally {
            pool.shutdownNow();
        }
        return found;
    }

    private String checkHttp(Network network, String base, boolean pinOnly) {
        HttpURLConnection connection = null;
        try {
            connection = (HttpURLConnection) network.openConnection(new URL(base + (pinOnly ? "/health?pairing=pin" : "/health")), Proxy.NO_PROXY);
            connection.setConnectTimeout(350);
            connection.setReadTimeout(350);
            connection.setInstanceFollowRedirects(false);
            if (connection.getResponseCode() != 200) return null;
            try (java.io.InputStream input = connection.getInputStream()) {
                byte[] reply = new byte[1024];
                int size = 0;
                while (size < reply.length) {
                    int count = input.read(reply, size, reply.length - size);
                    if (count < 0) break;
                    size += count;
                }
                String json = new String(reply, 0, size, StandardCharsets.US_ASCII);
                String app = new JSONObject(json).optString("app");
                                return (pinOnly ? "kharchabook-pin-v1".equals(app) : ("kharchabook".equals(app) || "kharchabook-pin-v1".equals(app))) ? base : null;
            }
        } catch (Exception ignored) {
            return null;
        } finally {
            if (connection != null) connection.disconnect();
        }
    }
}
