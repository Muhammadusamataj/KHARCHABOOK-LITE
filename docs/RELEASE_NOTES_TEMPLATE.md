# KharchaBook release — review template

Status: DRAFT. Publish only with the owner's explicit approval after the platform checks below pass.

Windows version: [version]  
Windows signed manifest sequence: [sequence]  
Android version and versionCode: [version and code]  
Android signed manifest sequence: [sequence]  

## User-facing assets and SHA-256

1. Windows Setup EXE: [filename] — [SHA-256]
2. Windows Signed Update ZIP: [filename] — [SHA-256]
3. Android release-signed APK: [filename] — [SHA-256]
4. Android Signed Update ZIP: [filename] — [SHA-256]
5. Complete combined source ZIP: [filename] — [SHA-256]

The source ZIP belongs only in the private repository after a privacy review. A separately approved public binary-only repository must omit the source archive. Signed machine-readable manifests, their signatures and binaries referenced by those manifests are additional feed assets; the five items above are the user-facing downloads.

## Changes and validation

[Describe behavior, data-preservation and actual pass/fail/skip results. Include disposable signed Windows upgrade and Android in-place update evidence when applicable. State any unverified behavior. Never include accounting records, personal files, credentials or keys.]
