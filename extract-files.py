#!/usr/bin/env -S PYTHONPATH=../../../tools/extract-utils python3
#
# SPDX-FileCopyrightText: 2024 The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

from extract_utils.fixups_blob import (
    blob_fixup,
    blob_fixups_user_type,
)
from extract_utils.fixups_lib import (
    lib_fixups,
    lib_fixups_user_type,
)
from extract_utils.main import (
    ExtractUtils,
    ExtractUtilsModule,
)

namespace_imports = [
    'hardware/mediatek',
    'hardware/mediatek/libion_mtk',
    'hardware/xiaomi',
    'vendor/xiaomi/libmali-r54',
    'vendor/xiaomi/mt6895-common',
    'vendor/xiaomi/xaga',
]

_pq_aidl_impl_patches = [
    # PQService::threadLoop PQ_VIRTUAL_GET_IRQ busy-wait -> usleep(10ms)
    (
        526584,
        bytes.fromhex('e5031faae6031f2ac8ea0194'),
        bytes.fromhex('00e284521f2003d5e8eb0194'),
    ),
]

_camera_halsensor_patches = [
    # Aristotle libcam.halsensor.so G_SENSOR_INFO payload size for the xaga
    # kernel (92B->88B). Do NOT shrink G_PCLK_BY_SCENARIO (16B->8B) or G_PCLK
    # (8B->4B): the 13T HAL reads pclk at offset 8 (u64 layout), while the
    # legacy 8B/4B ioctls return it at offset 4/0. Shrinking makes the HAL get
    # pclk=0, which leaves AE at exposure 0 / default gain. The kernel patch
    # provides dedicated _13T ioctl handlers for the original 13T payloads.
    (262628, bytes.fromhex('810bb072'), bytes.fromhex('010bb072')),
]

_camera_wa_sat_patches = [
    # Android 18 vendor linker namespace has no /system/lib64 libdmabufheap;
    # load it from /vendor/lib64 instead.
    (1303902, b'/system\x00', b'/vendor\x00'),
]

_camera_cameracustom_patches = [
    # Use xaga's 16:9 single-RAW recording mode custom5 for the Aristotle
    # BACK_WIDE multi-camera scenario instead of the 1-RAW Video mode.
    (
        44791,
        b'"SensorScenarioRecording": {"Zoom": "Video","VSDoF": "Video","3rdParty": "custom1","MtkDepthmap": "custom1"}',
        b'"SensorScenarioRecording":{"Zoom":"custom5","VSDoF":"custom5","3rdParty":"custom1","MtkDepthmap": "custom1"}',
    ),
    (
        47322,
        b'"SensorScenarioRecording": ["Video", "custom2"]',
        b'"SensorScenarioRecording":["custom5","custom2"]',
    ),
]

_camera_thirdparty_patches = [
    # SatSensorControl::init: cap mCameraNum to 2 so xaga's 2MP macro is not
    # included in SAT (fixes color tint and 1080p30 SyncHelper stalls).
    (1359100, bytes.fromhex('08fd42d3'), bytes.fromhex('48008052')),
    # MiSensorControlDecision::doDecision: for ultra-wide at logical zoom <=1,
    # skip the full-frame zoom reset so the physical sensor crop follows the
    # FOV-matched zoom from ZoomTranslator (otherwise UW stays at its ~0.7x
    # full-frame FOV and never zooms in below 1x).
    (0x7f38c, bytes.fromhex('60070035'), bytes.fromhex('1f2003d5')),
]

_camera_featurepolicy_patches = [
    # evaluateP1DMASetting_Streaming: only the master sensor updates the global
    # mcnrConfig, avoiding 4K/1080P dsNum mismatch aborts in P2GMgr::checkIO.
    (542572, bytes.fromhex('e1000054'), bytes.fromhex('1f2003d5')),
]

_camera_his_algos_patches = [
    # xaga has no OIS hardware. The Aristotle HIS algorithm enables OIS+EIS
    # for its wide/main lens configs (role 0), while ultra-wide (role 3) is
    # EIS-only. Without OIS data the expected OIS compensation produces the
    # reversed jump. Clear oisEnabled in the M9/M12A/M12GL/M12CN/N16U lens
    # configs and in the Conf default so main runs EIS-only like ultra-wide.
    (0x161c94, bytes.fromhex('68420939'), bytes.fromhex('7f420939')),
    (0x162c78, bytes.fromhex('68420939'), bytes.fromhex('7f420939')),
    (0x163c78, bytes.fromhex('68420939'), bytes.fromhex('7f420939')),
    (0x165190, bytes.fromhex('68420939'), bytes.fromhex('7f420939')),
    (0x1663d8, bytes.fromhex('68420939'), bytes.fromhex('7f420939')),
    (0x1ce44c, bytes.fromhex('69220f39'), bytes.fromhex('7f220f39')),
]

_ccci_mdinit_patches = [
    # Android 17 user-scoped /data/vendor_de is not writable by vendor_init and
    # the legacy /data/vendor_de/md path is no longer usable. Point ccci_mdinit
    # at /data/vendor/md, which is labelled data_vendor_de_md_file for CCCI.
    (0x38344, b'/data/vendor_de/md\x00', b'/data/vendor/md\x00\x00\x00\x00'),
]


def _patch_offsets_impl(
    patches,
    ctx,
    file,
    file_path,
    *args,
    tmp_dir=None,
    **kwargs,
):
    with open(file_path, 'r+b') as f:
        for offset, expected, replacement in patches:
            assert len(expected) == len(replacement)
            f.seek(offset)
            current = f.read(len(expected))
            if current == replacement:
                continue
            if current != expected:
                raise ValueError(
                    f'{file_path}: unexpected bytes at {offset}: '
                    f'{current.hex()} (wanted {expected.hex()})'
                )
            f.seek(offset)
            f.write(replacement)


def _patch_pq_aidl_impl(ctx, file, file_path, *args, **kwargs):
    _patch_offsets_impl(
        _pq_aidl_impl_patches, ctx, file, file_path, *args, **kwargs
    )


def _patch_camera_blob(patches):
    def _run(ctx, file, file_path, *args, **kwargs):
        _patch_offsets_impl(patches, ctx, file, file_path, *args, **kwargs)

    return _run


def _lib_fixup_renamed(lib, *args, **kwargs):
    return {
        'libtflite': 'libtflite_xaga',
        'vendor.xiaomi.hardware.displayfeature@1.0': 'vendor.xiaomi.hardware.displayfeature@1.0_xaga',
    }.get(lib)


def _lib_fixup_vendor_suffix(lib, partition, *args, **kwargs):
    return f'{lib}_{partition}' if partition == 'vendor' else None


lib_fixups: lib_fixups_user_type = {
    **lib_fixups,
    ('libtflite',): _lib_fixup_renamed,
    ('vendor.xiaomi.hardware.displayfeature@1.0',): _lib_fixup_renamed,
    (
        'libapu_mdw',
        'libapu_mdw_batch',
        'libneuron_graph_delegate.mtk',
        'libtflite_mtk',
        'vendor.mediatek.hardware.apuware.apusys-V5-ndk',
        'vendor.mediatek.hardware.apuware.utils-V1-ndk',
        'vendor.mediatek.hardware.apuware.utils@2.0',
        'vendor.mediatek.hardware.camera.isphal-V1-ndk',
        'vendor.mediatek.hardware.neuropilot.neuronservice-V1-ndk',
    ): _lib_fixup_vendor_suffix,
}

blob_fixups: blob_fixups_user_type = {
    'system_ext/priv-app/ImsService/ImsService.apk': blob_fixup()
        .apktool_patch('blob-patches/ImsService'),
    'system_ext/priv-app/MtkTelephonyAssist/MtkTelephonyAssist.apk': blob_fixup()
        .apktool_patch('blob-patches/MtkTelephonyAssist'),
    'system_ext/etc/init/init.vtservice.rc': blob_fixup()
        .regex_replace('start', 'enable'),
    'system_ext/lib64/libimsma.so': blob_fixup()
        .replace_needed('libsink.so', 'libsink-mtk.so'),
    'system_ext/lib64/libsink-mtk.so': blob_fixup()
        .add_needed('libaudioclient_shim.so'),
    # Android 17 split AudioSystem's parameter API out of libaudioclient into
    # libaudiobase; the Aristotle Engineer Mode audio JNI still expects it.
    (
        'system_ext/lib64/libem_audio_jni.so',
        'system_ext/lib64/libaudiotoolkit.so',
        'system_ext/lib/libem_audio_jni.so',
        'system_ext/lib/libaudiotoolkit.so',
    ): blob_fixup()
        .add_needed('libaudiobase.so'),
    'vendor/bin/ccci_mdinit': blob_fixup()
        .call(_patch_camera_blob(_ccci_mdinit_patches), need_tmp_dir=False),
    'vendor/etc/init/init.cccimdinit.rc': blob_fixup()
        .regex_replace('/data/vendor_de/md', '/data/vendor/md'),
    'vendor/lib64/mt6895/libcam.halsensor.so': blob_fixup()
        .call(_patch_camera_blob(_camera_halsensor_patches), need_tmp_dir=False),
    'vendor/lib64/libwa_sat.so': blob_fixup()
        .call(_patch_camera_blob(_camera_wa_sat_patches), need_tmp_dir=False),
    'vendor/lib64/mt6895/libcameracustom.so': blob_fixup()
        .call(_patch_camera_blob(_camera_cameracustom_patches), need_tmp_dir=False),
    'vendor/lib64/mt6895/libmtkcam_thirdparty.customer.so': blob_fixup()
        .call(_patch_camera_blob(_camera_thirdparty_patches), need_tmp_dir=False),
    'vendor/lib64/mt6895/libmtkcam_hal_core_featurepolicy.so': blob_fixup()
        .call(_patch_camera_blob(_camera_featurepolicy_patches), need_tmp_dir=False),
    'vendor/lib64/libHISCppAlgos.so': blob_fixup()
        .call(_patch_camera_blob(_camera_his_algos_patches), need_tmp_dir=False),
    'vendor/bin/mnld': blob_fixup()
        .replace_needed('libmnl.so', 'libmnl_mtk.so')
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so'),
    # xaga (unlike Aristotle 13T) has an Elliptic ultrasound proximity sensor.
    # Keep its subhal loaded alongside the new Aristotle sensor stack.
    'vendor/etc/sensors/hals.conf': blob_fixup()
        .add_line_if_missing('sensors.elliptic@2.0.so'),
    'vendor/lib64/hw/hwcomposer.mtk_common.so': blob_fixup()
        .replace_needed('android.hardware.graphics.common-V6-ndk.so', 'android.hardware.graphics.common-V7-ndk.so')
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so')
        .replace_needed('vendor.xiaomi.hardware.displayfeature@1.0.so', 'vendor.xiaomi.hardware.displayfeature@1.0_xaga.so'),
    'vendor/lib64/libdfintf.so': blob_fixup()
        .replace_needed('vendor.xiaomi.hardware.displayfeature@1.0.so', 'vendor.xiaomi.hardware.displayfeature@1.0_xaga.so'),
    'vendor/lib64/hw/mt6895/vendor.mediatek.hardware.pq_aidl-impl.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so')
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so')
        .call(_patch_pq_aidl_impl, need_tmp_dir=False),
    'vendor/bin/displayfeature': blob_fixup()
        .replace_needed('libtflite.so', 'libtflite_xaga.so'),
    'vendor/lib/hw/mt6895/vendor.mediatek.hardware.pq_aidl-impl.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so')
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so'),
    'odm/lib64/hw/displayfeature.default.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so')
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so'),
    'vendor/lib64/libHardwareBacklightcore.so': blob_fixup()
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so'),
    'vendor/lib64/mt6895/libmmlpqImpl.so': blob_fixup()
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so'),
    'vendor/lib64/libsilkybrightnesscore.so': blob_fixup()
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so'),
    'vendor/lib64/libpqxmlflagparser.so': blob_fixup()
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so'),
    'vendor/lib64/libpqxmlparser.so': blob_fixup()
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so'),
    'vendor/lib/mt6895/libmmlpqImpl.so': blob_fixup()
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so'),
    'vendor/lib/libpqxmlflagparser.so': blob_fixup()
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so'),
    'vendor/lib/libpqxmlparser.so': blob_fixup()
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so'),
    'odm/lib64/libmiXmlParser.so': blob_fixup()
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so'),
    'vendor/bin/hw/mt6895/android.hardware.graphics.allocator-V2-service-mediatek.mt6895': blob_fixup()
        .replace_needed('android.hardware.graphics.common-V6-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),
    'vendor/lib64/vendor.mediatek.hardware.pq_aidl-V7-ndk.so': blob_fixup()
        .replace_needed('android.hardware.graphics.common-V6-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),
    'vendor/lib64/vendor.mediatek.hardware.pq_aidl-V4-ndk.so': blob_fixup()
        .replace_needed('android.hardware.graphics.common-V6-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),
    'vendor/lib64/hw/mt6895/android.hardware.graphics.allocator-V2-mediatek.so': blob_fixup()
        .replace_needed('android.hardware.graphics.common-V6-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),
    'vendor/lib64/hw/mt6895/mapper.mediatek.so': blob_fixup()
        .replace_needed('android.hardware.graphics.common-V6-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),
    'vendor/lib/vendor.mediatek.hardware.pq_aidl-V7-ndk.so': blob_fixup()
        .replace_needed('android.hardware.graphics.common-V6-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),
    'vendor/lib/hw/mt6895/android.hardware.graphics.allocator-V2-mediatek.so': blob_fixup()
        .replace_needed('android.hardware.graphics.common-V6-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),
    'vendor/lib/hw/mt6895/mapper.mediatek.so': blob_fixup()
        .replace_needed('android.hardware.graphics.common-V6-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),
    'odm/lib64/libadaptivehdr.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so'),
    'odm/lib64/libcolortempmode.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so'),
    'odm/lib64/libdither.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so'),
    'odm/lib64/libdynamicelvss.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so'),
    'odm/lib64/libflatmode.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so'),
    'odm/lib64/libhistprocess.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so'),
    'odm/lib64/libmiBrightness.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so'),
    'odm/lib64/libmiSensorCtrl.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so'),
    'odm/lib64/libpaperMode.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so'),
    'odm/lib64/librhytheyecare.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so'),
    'odm/lib64/libsdr2hdr.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so'),
    'odm/lib64/libsre.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so'),
    'odm/lib64/libtruetone.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so'),
    'odm/lib64/libvideomode.so': blob_fixup()
        .replace_needed('android.hardware.sensors-V2-ndk.so', 'android.hardware.sensors-V3-ndk.so'),
    # The AIDL Codec2 HAL only needs the media/vdec/venc V4L2 nodes. It must
    # not keep the camera group, otherwise its V4L2 scanner can open the ISP
    # nodes (including dpe-vid /dev/video78) and trip the 7.3 kernel WARN_ON.
    'vendor/etc/init/android.hardware.media.c2-mediatek-64b.rc': blob_fixup()
        .regex_replace('group camera ', 'group '),
    # xaga's bootloader-loaded VCP firmware still writes decoder metadata at
    # fixed offsets near 0x1fe0 in the general/meta buffer. The Aristotle 4 KiB
    # metaBufferSize is too small for the new C2 parser, causing out-of-bounds
    # reads in finishWork()/getQpSumFromMetaBuffer() during playback.
    'vendor/etc/mtk_platform_codecs_config.xml': blob_fixup()
        .regex_replace('metaBufferSize="4096"', 'metaBufferSize="16384"'),
    # Match the Android 17 graphics common NDK ABI used by libgralloctypes;
    # the Aristotle codec blobs were built against V6.
    ('vendor/lib64/libcodec2_fsr.so', 'vendor/lib64/libcodec2_vpp_AIMEMC_plugin.so', 'vendor/lib64/libcodec2_vpp_AISR_plugin.so'): blob_fixup()
        .replace_needed('android.hardware.graphics.common-V6-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),
    # Cambridge camera/APU blobs were built against graphics common V5/V6.
    # AOSP 17 provides V7 (NDK ABI verified compatible with V5/V6).
    (
        'vendor/lib64/mt6895/libmtkcam_grallocutils.so',
        'vendor/lib64/mt6895/libmtkcam_grallocutils_aidlv2helper.so',
        'vendor/lib64/vendor.mediatek.hardware.camera.isphal-V1-ndk.so',
    ): blob_fixup()
        .replace_needed('android.hardware.graphics.common-V5-ndk.so', 'android.hardware.graphics.common-V7-ndk.so')
        .replace_needed('android.hardware.graphics.common-V6-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),
    # The Aristotle blob uses camera.common V2, which is the unfrozen AIDL
    # development version in Android 17; it only needs the frozen V1 symbols.
    'vendor/lib64/mt6895/libmtkcam_hal_aidl_common.so': blob_fixup()
        .replace_needed('android.hardware.camera.common-V2-ndk.so', 'android.hardware.camera.common-V1-ndk.so'),
    # Ancient VNDK ABI: the Aristotle camera/APU blobs still request
    # LIBNATIVEWINDOW symbol versions that Android 18 libnativewindow does not
    # export. Clear the version suffix so the unversioned symbols resolve.
    (
        'vendor/lib64/libMiPhotoFilter.so',
        'vendor/lib64/libalAILDC.so',
        'vendor/lib64/libalLDC.so',
        'vendor/lib64/libalhLDC.so',
        'vendor/lib64/libneuralnetworks_sl_driver_mtk_prebuilt.so',
        'vendor/lib64/libtflite_mtk.so',
        'vendor/lib64/mt6895/libneuron_adapter_mgvi.so',
        'system_ext/lib64/libapuwareutils_v2.mtk.so',
        'system_ext/lib64/libneuron_graph_delegate.mtk.so',
        'system_ext/lib64/libneuronservice_adapter.mtk.so',
        'system_ext/lib64/libneuronusdk_adapter.9.mtk.so',
        'system_ext/lib64/libneuronusdk_adapter.mtk.so',
        'system_ext/lib64/libtflite_mtk.mtk.so',
        'system_ext/lib64/libtflite_mtk.so',
    ): blob_fixup()
        .clear_symbol_version('AHardwareBuffer_acquire')
        .clear_symbol_version('AHardwareBuffer_allocate')
        .clear_symbol_version('AHardwareBuffer_createFromHandle')
        .clear_symbol_version('AHardwareBuffer_describe')
        .clear_symbol_version('AHardwareBuffer_getNativeHandle')
        .clear_symbol_version('AHardwareBuffer_isSupported')
        .clear_symbol_version('AHardwareBuffer_lock')
        .clear_symbol_version('AHardwareBuffer_lockPlanes')
        .clear_symbol_version('AHardwareBuffer_release')
        .clear_symbol_version('AHardwareBuffer_unlock'),
}  # fmt: skip

module = ExtractUtilsModule(
    'xaga-vndk202504',
    'xiaomi',
    blob_fixups=blob_fixups,
    lib_fixups=lib_fixups,
    namespace_imports=namespace_imports,
)

if __name__ == '__main__':
    utils = ExtractUtils.device(module)
    utils.run()
