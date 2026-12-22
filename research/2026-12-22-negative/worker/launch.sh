#!/bin/bash
# Run in a private scratch directory, once per free GPU. Usage: launch.sh image|video GPU PORT MASTER_PORT
set -eo pipefail
umask 077
here="$(cd "$(dirname "$0")" && pwd)"
base="${H3_BASE:?set H3_BASE to the H3 installation}"
source "$base/env.sh"
test -x "$PWD/clips/ffmpeg-bin" || ln -s "$(env -u IMAGEIO_FFMPEG_EXE python -c 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())')" "$PWD/clips/ffmpeg-bin"
export IMAGEIO_FFMPEG_EXE="$here/video-mux.sh"
mode="${1:?}"; gpu="${2:?}"; port="${3:?}"; master="${4:?}"
[[ "$gpu" =~ ^[0-9]+$ && "$port" =~ ^[0-9]+$ && "$master" =~ ^[0-9]+$ ]] || exit 2
test "$(nvidia-smi -i "$gpu" --query-gpu=memory.used --format=csv,noheader,nounits)" -lt 64 || exit 4
test ! -e "$port.own" || exit 3
export CUDA_VISIBLE_DEVICES="$gpu"
case "$mode" in
    image)
        args=(--model-path "$base/models/MiniMax-H3-Image" --text-encoder-path "$base/models/MiniMax-H3/text_encoder"
            --backend sglang --component-residency all=layerwise-offload
            --layerwise-prefetch-size transformer=1,text_encoder=1,video_vae=1 --minimax-h3-adaln-online true)
        ;;
    video|reference)
        # Use a GPU-resident VAE on the second setup to avoid shuttling decoder blocks per tile.
        placement=(--layerwise-offload-components dit,text_encoder,vae)
        if [[ "${RESIDENT_VAE:-0}" = 1 ]]; then
            placement=(--layerwise-offload-components dit,text_encoder --vae-cpu-offload false)
        fi
        variant=fl2va; if [ "$mode" = reference ]; then variant=ref2va; fi
        mkdir -m 700 "patch-$port"
        cp "$here/video-defaults.py" "patch-$port/sitecustomize.py"
        export NUMPY_MADVISE_HUGEPAGE=0
        export GUIDE_DEVICE="$gpu"
        export PYTHONPATH="$PWD/worker:$PWD/patch-$port:${PYTHONPATH:-}"
        args=(--model-path "$base/models/MiniMax-H3" --model-variant "$variant" --num-gpus 1 --tp-size 1 --ulysses-degree 1
            --encoder-parallel auto --performance-mode memory "${placement[@]}"
            --dit-offload-prefetch-size 1 --dit-layerwise-resident-layers 0 --enable-torch-compile false)
        ;;
    *) exit 2 ;;
esac
echo $$ > "$port.own"
export SGLANG_AUTO_NUMA_BIND=0
exec numactl --cpunodebind=2,3 --interleave=2,3 timeout --kill-after=40s 4250s sglang serve "${args[@]}" --host 127.0.0.1 --port "$port" --master-port "$master" > "$port.log" 2>&1
