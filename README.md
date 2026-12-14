# Filament Stock

Filament spools by brand, material and colour. An Android app (APK) that works offline and syncs with the
Filament Stock program on the PC whenever the phone is on the home Wi-Fi.

**Install on Android:** https://github.com/Jeh-byte/filament-stock/releases/latest/download/filament-stock.apk

## How it fits together
- `index.html`: the app screen, used by both the APK and the PC's browser view.
- `filament_stock.py`: the PC program. It keeps the list in `data/stock.json`, makes daily backups in `data/backups/`, and serves sync on port 8767. Its window shows the PC address and code to type into the phone.
- Each change is sent as a small operation (add, +/-, edit, delete) with a unique id, so taps made offline on the phone merge with changes made on the PC.

## Building
Every push to `main` builds a signed APK with GitHub Actions (Capacitor) and publishes a release.
The secrets `ANDROID_KEYSTORE_B64` and `ANDROID_KEYSTORE_PASSWORD` hold the signing key.
