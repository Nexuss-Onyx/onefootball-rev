#!/usr/bin/env python3
"""Generate targeted decompilation snippets under re_artifacts/jadx/snippets/.

Tool: androguard 4.1.4 Dalvik disassembly (jadx/JDK unavailable in the
analysis sandbox; see reports/FINAL_RE_REPORT.md -> Tooling). Output is
verbatim Dalvik bytecode listing (mnemonic + operands) for the named
class/method, plus generated inventory tables. Re-run:
    pip install androguard==4.1.4
    python3 scripts/dump_snippets.py
"""
import logging, pathlib, datetime
logging.disable(logging.CRITICAL)
from androguard.core.dex import DEX

DEX_PATH = "re_artifacts/decoded/classes2.dex"
OUT = pathlib.Path("re_artifacts/jadx/snippets")
OUT.mkdir(parents=True, exist_ok=True)
d = DEX(open(DEX_PATH, "rb").read())
CM = d.CM
date = "2026-12-21"

def header(title, cls, note):
    return (f"// {title}\n// Class: {cls}\n// DEX: re_artifacts/decoded/classes2.dex\n"
            f"// Tool: androguard 4.1.4 Dalvik disassembly (scripts/dump_snippets.py), {date}\n"
            f"// Note: {note}\n\n")

def dump_methods(cls, names):
    c = d.get_class(cls)
    out = []
    for m in c.get_methods():
        if m.get_name() not in names: continue
        out.append(f"=== {cls} -> {m.get_name()}{m.get_descriptor()} access={m.get_access_flags_string()}")
        code = m.get_code()
        if not code:
            out.append("  <no code>"); continue
        for ins in code.get_bc().get_instructions():
            out.append(f"  {ins.get_name():20s} {ins.get_output()}")
        out.append("")
    return "\n".join(out)

def js_interfaces(cls):
    c = d.get_class(cls)
    ad = c.annotations_directory_item
    rows = []
    if not ad or not ad.method_annotations: return rows
    for ma in ad.method_annotations:
        _cls, mname, desc = CM.get_method(ma.get_method_idx())
        types = []
        try:
            s = CM.get_annotation_set_item(ma.get_annotations_off())
            for ai in s.get_annotation_off_item():
                enc = CM.get_annotation_item(ai.get_annotation_off()).get_annotation()
                types.append(CM.get_type(enc.get_type_idx()))
        except Exception as e:
            types.append(f"ERR {e}")
        if any("JavascriptInterface" in t for t in types):
            rows.append(f"  @JavascriptInterface {mname}{''.join(desc)}")
    return rows

SNIPPETS = [
 ("01_MainActivity_onCreate.txt","MainActivity.onCreate - WebView created via Foxxum WebViewBuilder(FULL_HD, debug=false), cache mode 2, loadUrl(tvapp URL), ExoPlayerWebAppInterface(true) created, NPAW init, AndroidIAP (non-FireTV) / AmazonIAP onCreate",
  "Lde/motain/iliga/MainActivity;", ["onCreate"], "Hardcoded URL string also in BuildConfig.URL."),
 ("02_WebViewBuilder_settings_and_android_interface.txt","WebViewBuilder.buildWebSettings + buildWebView - JS/DOM/database enabled, file access allowed, media autoplay w/o gesture, plain WebViewClient, FoxxumWebViewInterface registered as 'Android', 3rd-party cookies on",
  "Lcom/foxxum/webviewlib/WebViewBuilder;", ["buildWebSettings","buildWebView"], "build() also gates setWebContentsDebuggingEnabled behind debug flag (MainActivity passes false)."),
 ("03_PlayerExoWebAppInterface_registration.txt","PlayerExoWebAppInterface.<init> - registers itself as window.ExoPlayer",
  "Lde/motain/iliga/exolib/PlayerExoWebAppInterface;", ["<init>"], "Only the (Context,WebView,boolean) ctor registers; boolean useIMASDK=true from MainActivity."),
 ("04_PlayerExoWebAppInterface_loadSource_loadMedia.txt","PlayerExoWebAppInterface.loadSource$lambda$3 + loadMedia$lambda$4 - JS source string -> PlayerExo.loadVideoUrl, showView, play/saveMediaItem; loadMedia -> PlayerExo.loadMediaItem(saved MediaItem or empty)",
  "Lde/motain/iliga/exolib/PlayerExoWebAppInterface;", ["loadSource$lambda$3","loadMedia$lambda$4"], "initExo() lazily creates PlayerExo."),
 ("05_PlayerExo_loadVideoUrl_loadLicenseUrl.txt","PlayerExo.loadVideoUrl (Uri.parse into videoUri) + loadLicenseUrl (drmType 'widevine'->C.WIDEVINE_UUID, 'playready'->C.PLAYREADY_UUID, else uuid left unset; licenseUri)",
  "Lde/motain/iliga/exolib/PlayerExo;", ["loadVideoUrl","loadLicenseUrl"], "Pauses if playing. Unknown drmType leaves uuid null - loadMediaItem then checkNotNull(uuid) would fail (defensive note)."),
 ("06_PlayerExo_initPlayer.txt","PlayerExo.initPlayer - ExoPlayer.Builder with DefaultTrackSelector(minVideoSize 1279x719), DefaultMediaSourceFactory(CustomDataSourceFactory), optional ImaAdsLoader (5s preload/VAST timeouts), AudioAttributes media/movie",
  "Lde/motain/iliga/exolib/PlayerExo;", ["initPlayer"], "useIMASDK=true in this app (MainActivity passes 1)."),
 ("07_PlayerExo_loadMediaItem.txt","PlayerExo.loadMediaItem - builds MediaItem: adsConfiguration(adTagUri) + raw-resource preroll item when licenseUri set, else videoUri; DrmConfiguration(uuid,licenseUri,multiSession=false,playClearContentWithoutKey=true,licenseRequestHeaders from drmHeaders[drmType]); subtitles from subtitlesConfig then cleared; setDrmSecurityLevel3() called in lambda before setMediaItem",
  "Lde/motain/iliga/exolib/PlayerExo;", ["loadMediaItem","loadMediaItem$lambda$4"], "Log strings 'Loading media: '."),
 ("08_PlayerExo_setDrmSecurityLevel3.txt","PlayerExo.setDrmSecurityLevel3$lambda$8 - FrameworkMediaDrm.newInstance(scheme), setPropertyString('securityLevel','L3'), DefaultDrmSessionManager.Builder(setUuidAndExoMediaDrmProvider, playClearSamplesWithoutKeys, multiSession from MediaItem, useDrmSessionsForClearContent(0,1?) , sessionKeepalive 604800000ms, keyRequestParameters=licenseRequestHeaders), HttpMediaDrmCallback(licenseUri)+setKeyRequestProperty per header",
  "Lde/motain/iliga/exolib/PlayerExo;", ["setDrmSecurityLevel3","setDrmSecurityLevel3$lambda$8"], "Provider reads licenseUri/headers/scheme/multiSession from the MediaItem DrmConfiguration."),
 ("09_PlayerExo_subtitles.txt","PlayerExo.setClosedCaptions (MediaItem.Subtitle(Uri.parse(subUrl), captionMimetype, captionLang, roleFlags=0, selectionFlags=0, captionLabel) appended to subtitlesConfig) + loadTextTrackLanguage (setPreferredTextLanguage) + toggleSubtitleView (SubtitleView visibility 0/8)",
  "Lde/motain/iliga/exolib/PlayerExo;", ["setClosedCaptions","loadTextTrackLanguage","toggleSubtitleView"], "Webapp JS never calls setClosedCaptions in the fetched build (see js_inventory)."),
 ("10_PlayerExoWebAppInterface_availableCaptions_getCurrentManifest.txt","PlayerExoWebAppInterface.availableCaptions (HLS: from MediaItem subtitleConfigurations id/uri/language/label; DASH: from ExoPlayer current Tracks group type 3; emits 'captionsavailable') + getCurrentManifest$lambda$9 (HLS multivariant subtitles/tags/baseUri -> 'manifestavailable', fragmentInfo)",
  "Lde/motain/iliga/exolib/PlayerExoWebAppInterface;", ["availableCaptions","getCurrentManifest$lambda$9","getCurrentManifest"], "JS build neither calls availableCaptions() nor listens for captionsavailable/manifestavailable (js_inventory)."),
 ("11_PlayerExoWebAppInterface_events.txt","PlayerExoWebAppInterface.executeEvent/getEventString - document.dispatchEvent(new CustomEvent('<eventId>', {detail:<json>})) via WebView.loadUrl('javascript:...') on UI thread; eventOnPlay example ('player_play')",
  "Lde/motain/iliga/exolib/PlayerExoWebAppInterface;", ["executeEvent","getEventString","eventOnPlay","eventOnReady"], "Full event-name table in snippet 17."),
 ("12_CustomDataSourceFactory_open.txt","CustomDataSourceFactory$CustomDataSource.open - scheme 'rawresource' -> RawResourceDataSource, else DefaultHttpDataSource.Factory (no custom UA/headers/TLS in app code)",
  "Lde/motain/iliga/exolib/CustomDataSourceFactory$CustomDataSource;", ["open","<init>"], "Factory ctor creates plain DefaultHttpDataSource$Factory."),
 ("13_DeviceInterface_getDeviceInfo.txt","DeviceInterface (window.Android) getDeviceInfo -> Device.getDeviceInfo JSON: manufacturer/model/hardware/brand/product/device/displayId/id/fingerprint/time + version{releaseCode,sdkVersion,codename,incremental,baseOs,securityPatch} + engInfo{board,host,tags,type,user,bootloader} + adTracking{advertisingId,limitAdTracking}",
  "Lcom/foxxum/webviewlib/javascript/DeviceInterface;", ["getDeviceInfo","close"], "Full field list from Device/DeviceKt dumps in reports; JS build calls Android.close() only (Foxxum framework code), not getDeviceInfo."),
 ("14_NPAWWebViewInterface.txt","NPAWWebViewInterface.<init> registers 'NPAWExoAdapter', accountCode='onefootball'; setOptions (Gson JSON -> Bundle -> AnalyticsOptions) + setAdapter$lambda$0 (NpawPluginProvider.initialize + Media3ExoPlayerAdapter)",
  "Lde/motain/iliga/exolib/npaw_analytics/NPAWWebViewInterface;", ["<init>","setOptions","setAdapter$lambda$0"], "JS side: window.NPAWExoAdapter.setAccount('onefootball') (main bundle)."),
 ("16_IAP_registrations.txt","IAP JS bridges: AndroidIAP.<init> registers 'AndroidIAP' (Google Billing), IapInterface.<init> registers 'AmazonIAP', AmazonIAPHelper.<init> registers 'AmazonIAPHelper'",
  "Lcom/foxxum/androidiap/AndroidIAP;", ["<init>"], "See snippet 15 table for @JavascriptInterface methods of each bridge object."),
]

for fname, title, cls, methods, note in SNIPPETS:
    body = dump_methods(cls, methods)
    if fname.startswith("16"):
        body += "\n" + dump_methods("Lcom/foxxum/amazoniap/IapInterface;", ["<init>"])
        body += "\n" + dump_methods("Lde/motain/iliga/AmazonIAPHelper;", ["<init>"])
    (OUT/fname).write_text(header(title, cls, note) + body)
    print("wrote", fname, len(body.splitlines()), "lines")

# 15: JS interface inventory table
lines = [header("All @JavascriptInterface methods by bridge object (annotation-verified via DEX annotations_directory_item)",
                "(multiple)", "window.<name> is the addJavascriptInterface name. sendCuesToWebView has only @Signature (NOT JS-exposed)."),
         "Registration names (addJavascriptInterface const-string in <init>):",
         "  window.Android            <- FoxxumWebViewInterface (WebViewBuilder.buildWebView)",
         "  window.ExoPlayer          <- PlayerExoWebAppInterface.<init>",
         "  window.NPAWExoAdapter     <- NPAWWebViewInterface.<init>",
         "  window.AndroidIAP         <- AndroidIAP.<init>",
         "  window.AmazonIAP          <- IapInterface.<init> (created by AmazonIAP)",
         "  window.AmazonIAPHelper    <- AmazonIAPHelper.<init>",
         ""]
for cls in ["Lde/motain/iliga/exolib/PlayerExoWebAppInterface;","Lcom/foxxum/webviewlib/javascript/DeviceInterface;",
            "Lcom/foxxum/webviewlib/FoxxumWebViewInterface;","Lde/motain/iliga/exolib/npaw_analytics/NPAWWebViewInterface;",
            "Lcom/foxxum/androidiap/AndroidIAP;","Lcom/foxxum/amazoniap/IapInterface;","Lde/motain/iliga/AmazonIAPHelper;"]:
    lines.append(cls)
    rows = js_interfaces(cls)
    lines.extend(rows if rows else ["  (none)"])
    lines.append("")
(OUT/"15_JS_interface_inventory.txt").write_text("\n".join(lines))
print("wrote 15_JS_interface_inventory.txt")

# 17: native -> JS event names (const-string scan of the relevant methods)
ev = d.get_class("Lde/motain/iliga/exolib/PlayerExoWebAppInterface;")
lines = [header("Native -> JS CustomEvent names dispatched by PlayerExoWebAppInterface (via executeEvent/loadUrl javascript:)",
                "Lde/motain/iliga/exolib/PlayerExoWebAppInterface;", "JS listeners verified in re_artifacts/webapp/js_inventory.txt (chunk 14).")]
want = ["eventOnEnded","eventOnError","eventOnFragmentLoaded","eventOnIdle","eventOnMute","eventOnPause","eventOnPlay",
        "eventOnPlaying","eventOnReady","eventOnSeeking","eventOnStop","eventOnTimeUpdate","eventOnUnMute","eventOnWaiting",
        "availableCaptions","getCurrentManifest$lambda$9","sendCuesToWebView","onGoogleIMAAdEvent","onGoogleIMAAdErrorEvent","eventAndroidOnPause","eventAndroidOnResume"]
for m in ev.get_methods():
    if m.get_name() in want:
        strs = []
        code = m.get_code()
        if code:
            for ins in code.get_bc().get_instructions():
                if ins.get_name().startswith("const-string"):
                    strs.append(ins.get_output())
        lines.append(f"{m.get_name()}{m.get_descriptor()}: {strs}")
(OUT/"17_native_to_js_events.txt").write_text("\n".join(lines))
print("wrote 17_native_to_js_events.txt")

# 18: BuildConfig static values
lines = [header("BuildConfig static field values (DEX encoded static_values via EncodedField.get_init_value)",
                "Lde/motain/iliga/BuildConfig;", "DEBUG field omitted (false encodes as no init value in androguard dump).")]
for cls in ["Lde/motain/iliga/BuildConfig;", "Lcom/foxxum/webviewlib/BuildConfig;"]:
    c = d.get_class(cls); lines.append(cls)
    for f in c.get_fields():
        v = f.get_init_value()
        val = v.get_value() if v is not None else None
        lines.append(f"  {f.get_name()} : {f.get_descriptor()} = {val!r}")
    lines.append("")
(OUT/"18_BuildConfig_values.txt").write_text("\n".join(lines))
print("wrote 18_BuildConfig_values.txt")
print("total snippets:", len(list(OUT.glob('*.txt'))))
