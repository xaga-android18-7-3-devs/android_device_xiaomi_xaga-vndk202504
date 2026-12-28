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


def _lib_fixup_renamed(lib, *args, **kwargs):
    return {
        'libtflite': 'libtflite_xaga',
        'vendor.xiaomi.hardware.displayfeature@1.0': 'vendor.xiaomi.hardware.displayfeature@1.0_xaga',
    }.get(lib)


lib_fixups: lib_fixups_user_type = {
    **lib_fixups,
    ('libtflite',): _lib_fixup_renamed,
    ('vendor.xiaomi.hardware.displayfeature@1.0',): _lib_fixup_renamed,
}

blob_fixups: blob_fixups_user_type = {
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
