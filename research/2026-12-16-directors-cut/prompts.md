# 《第二轨》｜入剪素材与原始生成指令

按首次使用顺序列出 83 份不同输入。后期版本沿用上游生成条件，原片和入剪文件分列。凭据与临时地址不参与展示。证据不足处保留空白。

[逐镜实画](storyboard.md) · [可机读记录](trace/sources.json) · [文字及哈希来源说明](trace/README.md) · [全部对白表演指令](performance.md)

未进本版的例子　[第四版擦碰提示词](../2026-12-15-blackbox/prompts/gouge.txt) · [原擦碰素材](../2026-12-15-blackbox/outputs/takes/gouge.mp4)。第六版隧道段使用了另一组素材。

<a id="src1"></a>

## 01　father　[镜 001](storyboard.md#shot1) [镜 003](storyboard.md#shot3) [镜 006](storyboard.md#shot6)

[入剪文件](../2026-12-15-blackbox/outputs/takes/father.mp4) · [上游文件](../2026-12-15-blackbox/outputs/takes/father.mp4) · [第一张可查条件图](../2026-12-15-blackbox/outputs/frames/father.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 22125960 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-blackbox/prompts/father.txt) · [首图提示词](../2026-12-15-blackbox/prompts/father-image.txt) · [首图生成回执](../2026-12-15-blackbox/logs/father-image.json) · [生成回执](../2026-12-15-blackbox/logs/father.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 11240440

条件　[first-frame](../2026-12-15-blackbox/outputs/frames/father.png)

**图像输入原文**

    Photograph. A rare candid 35mm production still from an original live action Hong Kong thriller. Night race in driving rain. Intimate oblique passenger-side profile extremely close on a weatherbeaten 53 year old Chinese male endurance racer, salt and pepper moustache, tired kind eyes under a scuffed ivory open-face helmet with two bright red longitudinal stripes, thick earpads and a small intercom microphone, navy blue firesuit, red shoulder harness, driving on the far left seat, deep in a dark racing cockpit. A dirty roll cage cuts diagonally behind his head. Raining outside the side window, blurred white floodlights, green and orange bokeh past his cheek. Smiling just a little, looking forward. Unretouched photographic textures, natural contrast, slight film grain. All the important details in the middle horizontal band. Widescreen. No overlays or typography.

**动态输入原文**

    Start with a warm smile as he talks into his microphone. Then alarm dawns on his face, eyes widen, jaw tightens and he braces against the harness as the car bucks violently on wet asphalt. Reflections of floodlights whip past his face, ending on a blinding white glare. Keep the composition tight on the helmeted driver. One continuous live-action shot in real time, natural shutter blur, no cuts, no transitions, no title or captions. Authentic location audio.

<a id="src2"></a>

## 02　rain　[镜 002](storyboard.md#shot2) [镜 005](storyboard.md#shot5)

[入剪文件](../2026-12-15-blackbox/outputs/optics/rain.mp4) · [上游文件](../2026-12-15-blackbox/outputs/takes/rail.mp4) · [第一张可查条件图](../2026-12-15-blackbox/outputs/frames/rail.png)

MiniMaxAI/MiniMax-H3 · fl2va + local-postprocess · 视频种子 22125980 · derived-recorded

程序化三维高斯雨滴/水雾曝光合成。 原始生成提示词、首图提示词、模型和种子继承自 origin，不代表后期输出发起过新的模型请求。

[视频提示词](../2026-12-15-blackbox/prompts/rail.txt) · [首图提示词](../2026-12-15-blackbox/prompts/rail-image.txt) · [首图生成回执](../2026-12-15-blackbox/logs/rail-image.json) · [生成回执](../2026-12-15-blackbox/logs/rail.json) · [后期溯源证据](../2026-12-15-blackbox/logs/rain-optics.json) · [后期溯源证据](../2026-12-15-blackbox/spray.py)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 11240460

条件　[first-frame](../2026-12-15-blackbox/outputs/frames/rail.png)

条件　[last-frame](../2026-12-15-blackbox/outputs/frames/blackout.png)

**图像输入原文**

    Photograph. A rare candid 35mm production still from an original live action Hong Kong thriller. Dark rain swept racing circuit at night. A point of view from just above the dashboard of a racing car. Floodlights flashing past on either side, empty wet runoff zone ahead. A red and white concrete safety barrier directly ahead in the distance, wet windscreen. No other cars. Dim dashboard visible at the very bottom. Unretouched photographic textures, natural contrast, slight film grain. All the important details in the middle horizontal band. Widescreen. No overlays or typography.

**动态输入原文**

    The race car blasts straight across a patch of wet asphalt in a downpour towards the red and white crash wall at headlong speed. The windshield wipers lash. Headlights hit the barrier as it suddenly fills our entire vision. Camera bolted to the dashboard. One continuous live-action shot in real time, natural shutter blur, no cuts, no transitions, no title or captions. Authentic location audio.

<a id="src3"></a>

## 03　panic　[镜 004](storyboard.md#shot4) [镜 069](storyboard.md#shot69) [镜 132](storyboard.md#shot132)

[入剪文件](../2026-12-15-blackbox/outputs/takes/panic.mp4) · [上游文件](../2026-12-15-blackbox/outputs/takes/panic.mp4) · [第一张可查条件图](../2026-12-15-blackbox/outputs/frames/panic.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 22125974 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-blackbox/prompts/panic.txt) · [首图提示词](../2026-12-15-blackbox/prompts/panic-image.txt) · [首图生成回执](../2026-12-15-blackbox/logs/panic-image.json) · [生成回执](../2026-12-15-blackbox/logs/panic.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 11240454

条件　[first-frame](../2026-12-15-blackbox/outputs/frames/panic.png)

**图像输入原文**

    Photograph. A rare candid 35mm production still from an original live action Hong Kong thriller. A very tight detail from the footwell of an old competition car. Driver view straight down. Three drilled racing pedals. The foot covers the brake, right in the middle, the silver clutch pedal is visible far to the left, the tall accelerator pedal is visible far to the right. Navy trouser leg, the right foot in a scuffed red leather racing boot with a white stripe is pressing the silver brake pedal. Dim cold light from a small instrument lamp and deep shadows, dust, scuffed black metal. Unretouched photographic textures, natural contrast, slight film grain. All the important details in the middle horizontal band. Widescreen. No overlays or typography.

**动态输入原文**

    The right foot in the red racing boot depresses the brake sharply. The toe and pedal plunge forward together all the way to the floor, heel braced. He tries once more as the car vibrates hard, camera stays on the metal pedal and red boot all the time. One continuous live-action shot in real time, natural shutter blur, no cuts, no transitions, no title or captions. Authentic location audio.

<a id="src4"></a>

## 04　71-lot　[镜 007](storyboard.md#shot7)

[入剪文件](../2026-12-15-redline/outputs/takes/71-lot.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/71-lot.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/71-lot.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123071 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/71-lot.txt) · [首图提示词](../2026-12-15-redline/prompts/71-lot-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/71-lot.json) · [输入与提示词快照](../2026-12-15-redline/logs/71-lot-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122071

条件　[first-frame](../2026-12-15-redline/outputs/frames/71-lot.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Gliding low view down a deep row of colorful luxury sports cars in an old industrial aircraft hangar during a night auction. First car a deep green Aston Martin DBS, further in a pearly white Bentley Continental GT, a royal blue Bugatti Chiron and finally a Rosso Corsa scarlet 1990 Ferrari F40, wedge nose with closed pop-up headlights, black belt stripe, huge integrated rectangular hoop rear wing and silver five-spoke wheels. Black tuxedo guests, real concert lights reflected in polished concrete and paint. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Glide fast past the aligned luxury cars, red tail lights and soft crowds reflected on the surfaces. Focus picks out the red Ferrari further down the line. Applause echoing and a ring of crystal glasses. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src5"></a>

## 05　01-port　[镜 008](storyboard.md#shot8)

[入剪文件](../2026-12-15-redline/outputs/takes/01-port.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/01-port.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/01-port.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123001 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/01-port.txt) · [首图提示词](../2026-12-15-redline/prompts/01-port-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/01-port.json) · [输入与提示词快照](../2026-12-15-redline/logs/01-port-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122001

条件　[first-frame](../2026-12-15-redline/outputs/frames/01-port.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Very wide atmospheric aerial helicopter view hovering just above rows of illuminated container cranes and stacks of boxes looking across dark sea at the distant high rise skyline, a single white passenger ferry at the dock, foreground steel cables. 35mm wide shot. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The helicopter glides quickly forward between towering cranes, passing their hanging cables to reveal the ferry terminal and pulsing city lights. Foam ripples across the water. Low diesel horn across the harbor, gulls and wind. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src6"></a>

## 06　02-hall　[镜 009](storyboard.md#shot9)

[入剪文件](../2026-12-15-redline/outputs/takes/02-hall.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/02-hall.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/02-hall.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123002 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/02-hall.txt) · [首图提示词](../2026-12-15-redline/prompts/02-hall-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/02-hall.json) · [输入与提示词快照](../2026-12-15-redline/logs/02-hall-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122002

条件　[first-frame](../2026-12-15-redline/outputs/frames/02-hall.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. A cavernous old port hangar converted into an intimate private classic car auction at night. Moving through a sparse crowd of elegant guests in dark eveningwear from behind, the clear focal point is a Rosso Corsa scarlet 1990 Ferrari F40, wedge nose with closed pop-up headlights, black belt stripe, huge integrated rectangular hoop rear wing and silver five-spoke wheels alone under warm old pendant lamps on the polished concrete. Wide composition, foreground silhouettes, real faces out of focus. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Steadicam threads through guests walking slowly apart to reveal the parked red Ferrari F40 in the warm pool of light, crystal glasses catch reflections. An auctioneer taps a gavel twice offscreen, hushed crowd ambience. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src7"></a>

## 07　04-courier　[镜 010](storyboard.md#shot10) [镜 015](storyboard.md#shot15)

[入剪文件](../2026-12-15-redline/outputs/takes/04-courier.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/04-courier.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/04-courier.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123004 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/04-courier.txt) · [首图提示词](../2026-12-15-redline/prompts/04-courier-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/04-courier.json) · [输入与提示词快照](../2026-12-15-redline/logs/04-courier-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122004

条件　[first-frame](../2026-12-15-redline/outputs/frames/04-courier.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Medium close profile at an elegant vintage car auction in an industrial shipping shed. a 31-year-old East Asian woman, slim oval face, short chin-length straight jet black bob with bangs, a single thin silver hoop earring and crimson leather racing jacket, ivory shirt, looking down at the scarlet hood of a parked Ferrari F40. Defocused wealthy guests and amber festoon lights, soft edge light on her jaw. Candid unposed character portrait on 75mm. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    She studies the parked car with a trace of sadness, then glances over her shoulder towards a sound, tenses and steps forward. Subtle shoulder camera moves closer with her, eyes sharply in focus. Restrained crowd sound. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src8"></a>

## 08　73-key　[镜 011](storyboard.md#shot11) [镜 138](storyboard.md#shot138)

[入剪文件](../2026-12-15-redline/outputs/takes/73-key.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/73-key.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/73-key.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123073 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/73-key.txt) · [首图提示词](../2026-12-15-redline/prompts/73-key-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/73-key.json) · [输入与提示词快照](../2026-12-15-redline/logs/73-key-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122073

条件　[first-frame](../2026-12-15-redline/outputs/frames/73-key.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Macro of a white well-used vintage open-face racing helmet with two thin parallel red stripes over the crown. Black leather chin strap. Resting on a dark wooden lot table next to a red Ferrari F40 at an elegant warehouse car auction. Close on chipped helmet paint, black lining, warm lamps and dark suits in deep bokeh. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    A woman’s bare hand in a red leather sleeve brushes gently across the red stripes on the white racing helmet. Camera holds close then racks focus to the red sports car in the background. Cloth noise, soft room murmur. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src9"></a>

## 09　08-blue　[镜 012](storyboard.md#shot12) [镜 023](storyboard.md#shot23)

[入剪文件](../2026-12-15-redline/outputs/takes/08-blue.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/08-blue.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/08-blue.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123008 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/08-blue.txt) · [首图提示词](../2026-12-15-redline/prompts/08-blue-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/08-blue.json) · [输入与提示词快照](../2026-12-15-redline/logs/08-blue-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122008

条件　[first-frame](../2026-12-15-redline/outputs/frames/08-blue.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Outside the same industrial car auction hangar, looking past a blurred chainlink fence into a concrete courtyard. a 29-year-old East Asian man with close buzz cut hair and faint mustache, wearing a petrol-blue satin bomber jacket with orange collar lining leans against the front fender of a pale ice blue modern Porsche 911 Turbo S coupe with silver wheels and raised factory rear wing, one hand raised to his earpiece. Damp concrete, steel roller doors, old lights, reflections. Cinema medium wide. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The young man raises his chin and listens, glances toward the exit then walks quickly around to the driver door of the ice blue coupe. Tracking behind the foreground chainlink fence, an engine fires up nearby. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src10"></a>

## 10　91-whisper　[镜 013](storyboard.md#shot13)

[入剪文件](../2026-12-15-crossing/outputs/takes/91-whisper.mp4) · [上游文件](../2026-12-15-crossing/outputs/takes/91-whisper.mp4) · [第一张可查条件图](../2026-12-15-crossing/outputs/frames/91-whisper.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 30857004 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-crossing/prompts/91-whisper.txt) · [实际条件对应的首图提示词](../2026-12-15-redline/prompts/91-whisper-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-crossing/logs/91-whisper.json) · [输入与提示词快照](../2026-12-15-crossing/logs/91-whisper-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122091

条件　[first-frame](../2026-12-15-crossing/outputs/frames/91-whisper.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Close shot on a wooden desk inside a warehouse hangar, lid open on one compact vivid orange rugged waterproof equipment case the size of a lunchbox, black handle and two black snap latches, clean blank ribbed lid, black corrugated eggshell foam. Nestled in a cutout is a compact black vintage car recording unit. A woman in a red leather sleeve is reaching for the small device, only her hands in frame. Shallow focus amber pendant highlights. Precise, material detail, no writing. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The hand brushes along the matte black recording unit, a second hand moves across the lens and the orange lid clicks shut. Tight macro, slow rising focus pull, familiar hard snap and whispers. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src11"></a>

## 11　21-card　[镜 014](storyboard.md#shot14) [镜 021](storyboard.md#shot21) [镜 049](storyboard.md#shot49)

[入剪文件](../2026-12-15-redline/outputs/takes/21-card.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/21-card.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/21-card.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123021 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/21-card.txt) · [首图提示词](../2026-12-15-redline/prompts/21-card-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/21-card.json) · [输入与提示词快照](../2026-12-15-redline/logs/21-card-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122021

条件　[first-frame](../2026-12-15-redline/outputs/frames/21-card.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Extreme photographic insert, unposed, overhead view down at a tiny dark blue SD memory card with diagonal notch and exposed gold contacts resting flat in the open bare palm of a woman in crimson leather sleeves, dark red fabric seat out of focus behind. Cool dashboard light, empty shadow around the hand, textured skin. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Her fingers slowly fold tightly over the small blue memory card, hiding it completely. Macro camera drifts inward as warm light skims across her fingers. Faint muffled engine. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src12"></a>

## 12　62-siren　[镜 016](storyboard.md#shot16)

[入剪文件](../2026-12-15-blackbox/outputs/optics/62-siren.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/62-siren.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/62-siren.png)

MiniMaxAI/MiniMax-H3 · fl2va + local-postprocess · 视频种子 26123062 · derived-filename-inference

黑箱版光学后期；仓库未保留该输出的独立渲染回执。 原始生成提示词、首图提示词、模型和种子继承自 origin，不代表后期输出发起过新的模型请求。 输入关系仅为文件名与同轮记录推断，未找到逐条渲染回执。

[视频提示词](../2026-12-15-redline/prompts/62-siren.txt) · [首图提示词](../2026-12-15-redline/prompts/62-siren-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/62-siren.json) · [输入与提示词快照](../2026-12-15-redline/logs/62-siren-input.json) · [后期溯源证据](../2026-12-15-blackbox/direct.py)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122062

条件　[first-frame](../2026-12-15-redline/outputs/frames/62-siren.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Long view from the damp quay at a working Asian ferry terminal, a large white passenger ferry with a blue stripe moored beside a chipped concrete wharf, thick mooring rope and bollard crossing the foreground, open gangway, small distant crew preparing to board. Early sea mist, sun reflected from white superstructure and rippling blue water. Filmic 65mm. First pale apricot sunrise after rain in a busy Pacific container port. Damp asphalt, raw steel and concrete, ocean mist, peach sidelight, blue hills in haze, subtle lens flare. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Camera moves briskly along the quay railing as crew members haul in a wet rope, a flock of gulls takes off into frame. The white ferry sounds its deep resonant departure horn and water churns behind the hull. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src13"></a>

## 13　64-wait　[镜 017](storyboard.md#shot17)

[入剪文件](../2026-12-15-blackbox/outputs/optics/64-wait.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/64-wait.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/64-wait.png)

MiniMaxAI/MiniMax-H3 · fl2va + local-postprocess · 视频种子 26123064 · derived-filename-inference

黑箱版光学后期；仓库未保留该输出的独立渲染回执。 原始生成提示词、首图提示词、模型和种子继承自 origin，不代表后期输出发起过新的模型请求。 输入关系仅为文件名与同轮记录推断，未找到逐条渲染回执。

[视频提示词](../2026-12-15-redline/prompts/64-wait.txt) · [首图提示词](../2026-12-15-redline/prompts/64-wait-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/64-wait.json) · [输入与提示词快照](../2026-12-15-redline/logs/64-wait-input.json) · [后期溯源证据](../2026-12-15-blackbox/direct.py)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122064

条件　[first-frame](../2026-12-15-redline/outputs/frames/64-wait.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. A 42 year old East Asian woman investigative photojournalist in a clean ivory trench coat, black hair in a low ponytail, black professional camera on a strap across her chest. Waiting near the gangway of a large white passenger ferry, facing the pier, the sea breeze lifting her coat. Anxious and watchful, medium 50mm. First pale apricot sunrise after rain in a busy Pacific container port. Damp asphalt, raw steel and concrete, ocean mist, peach sidelight, blue hills in haze, subtle lens flare. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The reporter looks up in relief as an engine gets closer, lowers her black camera and walks urgently forward into the breeze. Ferry horn trails off, water and fast footsteps. Gentle handheld camera. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src14"></a>

## 14　06-watch　[镜 018](storyboard.md#shot18)

[入剪文件](../2026-12-15-redline/outputs/takes/06-watch.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/06-watch.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/06-watch.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123006 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/06-watch.txt) · [首图提示词](../2026-12-15-redline/prompts/06-watch-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/06-watch.json) · [输入与提示词快照](../2026-12-15-redline/logs/06-watch-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122006

条件　[first-frame](../2026-12-15-redline/outputs/frames/06-watch.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. At a gallery above a luxury car auction, a stern 55-year-old man with swept back silver hair, square jaw, salt and pepper stubble, black suit and open black shirt behind smoked glass, overlooking the hangar, serious eyes looking down to the left, hand at a tiny earpiece, soft foreground reflections of amber pendant lamps and auction guests, 85mm tight candid portrait. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    He follows someone below with his eyes, touches his earpiece and murmurs one short order in a low voice, then turns away from the glass. Slow handheld drift, sparse sound of glass and room tone. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src15"></a>

## 15　pair　[镜 019](storyboard.md#shot19) [镜 029](storyboard.md#shot29)

[入剪文件](../2026-12-15-crossing/outputs/takes/pair.mp4) · [上游文件](../2026-12-15-crossing/outputs/takes/pair.mp4) · [第一张可查条件图](../2026-12-15-crossing/outputs/frames/pair.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 30856004 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-crossing/prompts/pair.txt) · [首图提示词](../2026-12-15-crossing/prompts/pair-image.txt) · [首图生成回执](../2026-12-15-crossing/logs/stills.out) · [生成回执](../2026-12-15-crossing/logs/pair.json) · [输入与提示词快照](../2026-12-15-crossing/logs/pair-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 915030

条件　[first-frame](../2026-12-15-crossing/outputs/frames/pair.png)

**图像输入原文**

    A candid live action 35mm frame from a prestige chase thriller. Two identical boxy black Mercedes-Benz G63s parked facing camera on wet tarmac in the open bay of a harbor depot. The left SUV has one bold white racing stripe on its hood running over roof. The other all black SUV has two bright amber lower fog lights glowing below its white headlights. Symmetric composition, 40 mm. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Single unbroken live action movie shot, real time. Low slow push forward as engines start. The twin amber lamps of the right SUV glow bright and reflect on the wet ground. The white-striped SUV on the left rolls away first, wheels slowly turning. Low engine growl. Consistent vehicles, identity and light, natural weight and inertia, fine photographic motion blur. No cut or transition, no slow motion, no title or graphics. Synchronous realistic location sound, no voices and no music.

<a id="src16"></a>

## 16　lift　[镜 020](storyboard.md#shot20)

[入剪文件](../2026-12-16-pickup/outputs/lift.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/07-loader.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/07-loader.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va + local-postprocess · 视频种子 26123007 · derived-recorded

本地裁帧与逐帧裁切；未重新调用生成模型。 原始生成提示词、首图提示词、模型和种子继承自 origin，不代表后期输出发起过新的模型请求。

[视频提示词](../2026-12-15-redline/prompts/07-loader.txt) · [首图提示词](../2026-12-15-redline/prompts/07-loader-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/07-loader.json) · [输入与提示词快照](../2026-12-15-redline/logs/07-loader-input.json) · [后期溯源证据](../2026-12-16-pickup/logs/lift.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122007

条件　[first-frame](../2026-12-15-redline/outputs/frames/07-loader.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Low candid view into the open passenger scissor door of a bright sunflower-yellow Lamborghini Aventador SVJ with black rims and black rear wing parked in a concrete underground garage under a luxury auction hangar. a 32-year-old Black woman with tight black cornrow braids pulled back, small gold hoop earrings and a yellow racing jacket with narrow black stripes leans over from outside the door with one compact vivid orange rugged waterproof equipment case the size of a lunchbox, black handle and two black snap latches, clean blank ribbed lid tucked under her arm. Authentic garage clutter and local amber fluorescents. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The braided woman lowers the orange case onto the passenger seat, straightens up, steps back and checks the lane behind her. The low handheld camera follows her. The yellow car is parked. Plastic case clunk, hard echoes. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src17"></a>

## 17　07-loader　[镜 022](storyboard.md#shot22)

[入剪文件](../2026-12-15-redline/outputs/takes/07-loader.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/07-loader.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/07-loader.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123007 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/07-loader.txt) · [首图提示词](../2026-12-15-redline/prompts/07-loader-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/07-loader.json) · [输入与提示词快照](../2026-12-15-redline/logs/07-loader-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122007

条件　[first-frame](../2026-12-15-redline/outputs/frames/07-loader.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Low candid view into the open passenger scissor door of a bright sunflower-yellow Lamborghini Aventador SVJ with black rims and black rear wing parked in a concrete underground garage under a luxury auction hangar. a 32-year-old Black woman with tight black cornrow braids pulled back, small gold hoop earrings and a yellow racing jacket with narrow black stripes leans over from outside the door with one compact vivid orange rugged waterproof equipment case the size of a lunchbox, black handle and two black snap latches, clean blank ribbed lid tucked under her arm. Authentic garage clutter and local amber fluorescents. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The braided woman lowers the orange case onto the passenger seat, straightens up, steps back and checks the lane behind her. The low handheld camera follows her. The yellow car is parked. Plastic case clunk, hard echoes. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src18"></a>

## 18　11-ignition　[镜 024](storyboard.md#shot24)

[入剪文件](../2026-12-15-redline/outputs/takes/11-ignition.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/11-ignition.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/11-ignition.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123011 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/11-ignition.txt) · [首图提示词](../2026-12-15-redline/prompts/11-ignition-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/11-ignition.json) · [输入与提示词快照](../2026-12-15-redline/logs/11-ignition-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122011

条件　[first-frame](../2026-12-15-redline/outputs/frames/11-ignition.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Inside the black minimalist cockpit of a vintage Italian supercar. Extreme close profile of a bare right hand in a red leather sleeve wrapped around the round black knob of an H pattern gated metal manual gear shifter. Aluminum gear gate, narrow black center console, worn Alcantara, moving cool lights through the glass. 85mm. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The hand decisively pushes the lever through the silver gate, clicks home and quickly withdraws. V8 revs dip and surge back up. Authentic engine vibration, reflections shift across the metal. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src19"></a>

## 19　14-yellow　[镜 025](storyboard.md#shot25)

[入剪文件](../2026-12-15-redline/outputs/takes/14-yellow.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/14-yellow.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/14-yellow.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123014 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/14-yellow.txt) · [首图提示词](../2026-12-15-redline/prompts/14-yellow-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/14-yellow.json) · [输入与提示词快照](../2026-12-15-redline/logs/14-yellow-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122014

条件　[first-frame](../2026-12-15-redline/outputs/frames/14-yellow.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Three quarter rear, ten inches off the road following a bright sunflower-yellow Lamborghini Aventador SVJ with black rims and black rear wing at speed down a wet avenue of blue port warehouses with cream cargo doors. The sharp red Y shaped lights under the black wing, shimmering wheel blur, mist against the lens, cinematic kinetic car photography. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Follow inches above pavement as the yellow Lamborghini blasts past corrugated loading docks, drives quickly away with a fierce spray of water and darts left into the lit avenue. High revving V12 and sharp gear changes. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src20"></a>

## 20　09-gate　[镜 026](storyboard.md#shot26)

[入剪文件](../2026-12-15-redline/outputs/takes/09-gate.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/09-gate.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/09-gate.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123009 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/09-gate.txt) · [首图提示词](../2026-12-15-redline/prompts/09-gate-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/09-gate.json) · [输入与提示词快照](../2026-12-15-redline/logs/09-gate-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122009

条件　[first-frame](../2026-12-15-redline/outputs/frames/09-gate.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. At ground level across the wet concrete apron of a harborside auction hangar. Three quarter front view of a Rosso Corsa scarlet 1990 Ferrari F40, wedge nose with closed pop-up headlights, black belt stripe, huge integrated rectangular hoop rear wing and silver five-spoke wheels just leaving a dark corrugated steel loading bay under yellow security lamps. Tire spray, damp dark street, slight background motion blur. Low long lens. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The red Ferrari F40 bursts out of the garage, turns sharply onto the road and accelerates past the lens. Fast smooth pan follows to the iconic high wing and round tail lights as it streaks away with a thin trail of spray. Rising V8 engine and rolling tires. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src21"></a>

## 21　85-launch　[镜 027](storyboard.md#shot27)

[入剪文件](../2026-12-15-redline/outputs/takes/85-launch.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/85-launch.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/85-launch.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123085 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/85-launch.txt) · [首图提示词](../2026-12-15-redline/prompts/85-launch-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/85-launch.json) · [输入与提示词快照](../2026-12-15-redline/logs/85-launch-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122085

条件　[first-frame](../2026-12-15-redline/outputs/frames/85-launch.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Low macro trailer angle outside a damp auction hall, rear three-quarter close-up with both exhausts and tail lights visible on a pale ice blue modern Porsche 911 Turbo S coupe with silver wheels and raised factory rear wing. The same blue paint and red taillight strip reflected in puddled concrete. One pair of red Ferrari lights already disappearing up road in background, cobblestones, orange streetlamp overhead. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Ice blue Porsche rear squats under full acceleration as wheels spin and grip. The coupe pulls forward rapidly to follow the distant red car and disappears around the corner. Stay very close to ground for tire spray. Flat six engine snarls. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src22"></a>

## 22　20-pair　[镜 028](storyboard.md#shot28) [镜 030](storyboard.md#shot30) [镜 032](storyboard.md#shot32)

[入剪文件](../2026-12-15-redline/outputs/takes/20-pair.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/20-pair.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/20-pair.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123020 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/20-pair.txt) · [首图提示词](../2026-12-15-redline/prompts/20-pair-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/20-pair.json) · [输入与提示词快照](../2026-12-15-redline/logs/20-pair-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122020

条件　[first-frame](../2026-12-15-redline/outputs/frames/20-pair.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Low rear view on an industrial expressway. Exactly two supercars side by side approaching an overpass, a Rosso Corsa scarlet 1990 Ferrari F40, wedge nose with closed pop-up headlights, black belt stripe, huge integrated rectangular hoop rear wing and silver five-spoke wheels on left and a bright sunflower-yellow Lamborghini Aventador SVJ with black rims and black rear wing on right already half a length ahead. Distinct rear wings, tail lights, dense illuminated skyline, wet center line running to horizon, mist thrown up by back tires. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Pursuit rig matches the two cars surging ahead side by side, then the yellow Lamborghini accelerates away on the right, streaks past concrete columns. Both cars always face forward and visibly roll. Two engines climbing in counterpoint. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src23"></a>

## 23　84-yellowin　[镜 031](storyboard.md#shot31)

[入剪文件](../2026-12-15-redline/outputs/takes/84-yellowin.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/84-yellowin.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/84-yellowin.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123084 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/84-yellowin.txt) · [首图提示词](../2026-12-15-redline/prompts/84-yellowin-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/84-yellowin.json) · [输入与提示词快照](../2026-12-15-redline/logs/84-yellowin-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122084

条件　[first-frame](../2026-12-15-redline/outputs/frames/84-yellowin.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Interior shot entirely INSIDE the dark cockpit of a luxury sportscar at speed. Front 3/4 closeup portrait of a 32-year-old Black woman with tight black cornrow braids pulled back, small gold hoop earrings and a yellow racing jacket with narrow black stripes. Seat belt strapped across chest, solid black roof immediately above her head and yellow stitched seat behind her neck, black A pillar frames edge of face. Blue shadows on her cheek and streaks of amber light outside rain dotted side glass. Eye-level. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    A slight grin crosses her face, she takes a quick look to one side then steers with confidence. Strips of city light wash across her face as the cabin bucks a little on uneven road. Strong high engine sound. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src24"></a>

## 24　night　[镜 033](storyboard.md#shot33) [镜 034](storyboard.md#shot34)

[入剪文件](../2026-12-15-recast/outputs/takes/night.mp4) · [上游文件](../2026-12-15-recast/outputs/takes/night.mp4) · [第一张可查条件图](../2026-12-15-recast/outputs/frames/night.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 23521511 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-recast/prompts/night.txt) · [首图提示词](../2026-12-15-recast/prompts/night-image.txt) · [首图生成回执](../2026-12-15-recast/logs/camera.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 23121511

条件　[first-frame](../2026-12-15-recast/outputs/frames/night.png)

**图像输入原文**

    Photochemical live-action anamorphic action thriller, practical stunt photography, beautiful finely textured real materials, road spray, cinematic lighting and real lens imperfections. Single wide full-bleed movie frame. Key action in the middle horizontal strip. No caption, text, watermark or borders. Before sunrise in a dark blue working container port, sodium yellow overhead lamps and subdued glistening cyan reflections on rain-soaked asphalt, very dark surroundings, headlamps on. Extremely LOW side tracking camera at wheel height races alongside a classic scarlet 1990 Ferrari F40 hardtop with a rigid solid red roof, black belt stripe, low wedge, silver five-spoke rims and tall integrated rectangular red rear hoop wing, nose pointing right, against dark motion streaked industrial sheds. Wet pavement streaks. The standing water erupts in its wake, radial blur on spokes. Strong forward motion. No other cars.

**动态输入原文**

    A screaming Ferrari F40 blows through the dark docklands at extreme speed. The low chase vehicle struggles to keep up. Wheels rapidly spinning, ground blazing past in streaks of golden light, water fans out from under the wheels. Keep the camera beside the same car. One single continuous live-action real-time shot. No speed ramping, camera cuts or transitions. No writing. Authentic shutter blur and believable dynamics.

<a id="src25"></a>

## 25　mirror　[镜 035](storyboard.md#shot35)

[入剪文件](../2026-12-15-crossing/outputs/takes/mirror.mp4) · [上游文件](../2026-12-15-crossing/outputs/takes/mirror.mp4) · [第一张可查条件图](../2026-12-15-crossing/outputs/frames/mirror.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 30857001 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-crossing/prompts/mirror.txt) · [首图提示词](../2026-12-15-crossing/prompts/mirror-image.txt) · [首图生成回执](../2026-12-15-crossing/logs/stills.out) · [生成回执](../2026-12-15-crossing/logs/mirror.json) · [输入与提示词快照](../2026-12-15-crossing/logs/mirror-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 915022

条件　[first-frame](../2026-12-15-crossing/outputs/frames/mirror.png)

**图像输入原文**

    A candid live action 35mm frame from a prestige chase thriller. Extreme close shot of the glossy red rectangular driver side mirror on a classic Ferrari F40 on the left. Reflected in the mirror is the front grille of a boxy black Mercedes G63 SUV with ONE broad white racing stripe centered along its black hood and roof, round headlights and a spare wheel on its tailgate gaining rapidly. Tiny beads of rain on the red housing. Out of focus blue warehouses sliding by. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Single unbroken live action movie shot, real time. Camera attached to the red car looks into its left door mirror. In the reflection the striped black SUV approaches fast, its grille getting larger. Vibration from the accelerating car, wind blows tiny droplets across the glass. Consistent vehicles, identity and light, natural weight and inertia, fine photographic motion blur. No cut or transition, no slow motion, no title or graphics. Synchronous realistic location sound, no voices and no music.

<a id="src26"></a>

## 26　17-corner-white-stripe　[镜 036](storyboard.md#shot36)

[入剪文件](../2026-12-15-crossing/outputs/pass/17-corner-white-stripe.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/17-corner.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/17-corner.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va + local-postprocess · 视频种子 26123017 · derived-recorded

逐帧跟踪车体平面并合成白色车队条纹；保留原视频音轨。 原始生成提示词、首图提示词、模型和种子继承自 origin，不代表后期输出发起过新的模型请求。

[视频提示词](../2026-12-15-redline/prompts/17-corner.txt) · [首图提示词](../2026-12-15-redline/prompts/17-corner-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/17-corner.json) · [输入与提示词快照](../2026-12-15-redline/logs/17-corner-input.json) · [后期溯源证据](../2026-12-15-crossing/pass.py)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122017

条件　[first-frame](../2026-12-15-redline/outputs/frames/17-corner.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. From a high pedestrian walkway looking down diagonally on a tight wet industrial city junction between faded brick warehouses. a Rosso Corsa scarlet 1990 Ferrari F40, wedge nose with closed pop-up headlights, black belt stripe, huge integrated rectangular hoop rear wing and silver five-spoke wheels moving left to right, being pursued by a glossy jet-black current Mercedes-Benz G63, square boxy five-door SUV, round headlights, rear-mounted spare wheel one car length behind. Two vehicles on the same road, clear grid of puddles, street lamps reflected, long-lens action unit. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The red Ferrari carries speed through the bend, rear stepping out briefly as it straightens. The black G63 leans heavily after it on the same line, each kicks out a wake of spray. Whip pan to keep both cars visible, tires squeal and engines echo. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src27"></a>

## 27　13-pilot　[镜 037](storyboard.md#shot37) [镜 040](storyboard.md#shot40) [镜 046](storyboard.md#shot46)

[入剪文件](../2026-12-15-redline/outputs/takes/13-pilot.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/13-pilot.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/13-pilot.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123013 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/13-pilot.txt) · [首图提示词](../2026-12-15-redline/prompts/13-pilot-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/13-pilot.json) · [输入与提示词快照](../2026-12-15-redline/logs/13-pilot-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122013

条件　[first-frame](../2026-12-15-redline/outputs/frames/13-pilot.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Tight passenger seat view of a 31-year-old East Asian woman, slim oval face, short chin-length straight jet black bob with bangs, a single thin silver hoop earring and crimson leather racing jacket, ivory shirt driving a 1990 red Italian sports car. Deep red bucket seat, a dark seat belt, worn black dashboard, both hands on the wheel, eyes forward, blue port lights and golden streaks in the window behind. 50mm profile. Face centered. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    She checks the mirror in a flash, locks her eyes back on the road and works the steering wheel as streetlights flash rapidly across her face. Passenger mounted camera vibrates, high engine and wipers. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src28"></a>

## 28　lamps　[镜 038](storyboard.md#shot38) [镜 053](storyboard.md#shot53)

[入剪文件](../2026-12-15-crossing/outputs/takes/lamps.mp4) · [上游文件](../2026-12-15-crossing/outputs/takes/lamps.mp4) · [第一张可查条件图](../2026-12-15-crossing/outputs/frames/lamps.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 30856003 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-crossing/prompts/lamps.txt) · [首图提示词](../2026-12-15-crossing/prompts/lamps-image.txt) · [首图生成回执](../2026-12-15-crossing/logs/stills.out) · [生成回执](../2026-12-15-crossing/logs/lamps.json) · [输入与提示词快照](../2026-12-15-crossing/logs/lamps-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 915021

条件　[first-frame](../2026-12-15-crossing/outputs/frames/lamps.png)

**图像输入原文**

    A candid live action 35mm frame from a prestige chase thriller. Low front tracking shot looking backward from a camera car. Filling the left foreground is an ice blue Porsche 911 Turbo S with a small raised wing, close behind it in the lane on the right is a boxy pure black Mercedes G63 with two brilliant amber fog lights below its white headlights, black roof. Both facing us racing on wet freight yard tarmac with railroad tracks and container stacks. Strong twin orange lamp reflections in puddles. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Single unbroken live action movie shot, real time. Camera racing backwards with the blue Porsche. Black SUV closes in on its right rear quarter, two low AMBER lamps glow and throw warm reflections onto the blue door. Spray flies behind spinning tires, both cars stay on screen. Consistent vehicles, identity and light, natural weight and inertia, fine photographic motion blur. No cut or transition, no slow motion, no title or graphics. Synchronous realistic location sound, no voices and no music.

<a id="src29"></a>

## 29　flyby　[镜 039](storyboard.md#shot39) [镜 041](storyboard.md#shot41) [镜 042](storyboard.md#shot42)

[入剪文件](../2026-12-15-blackbox/outputs/takes/flyby.mp4) · [上游文件](../2026-12-15-blackbox/outputs/takes/flyby.mp4) · [第一张可查条件图](../2026-12-15-blackbox/outputs/frames/flyby.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 22125976 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-blackbox/prompts/flyby.txt) · [首图提示词](../2026-12-15-blackbox/prompts/flyby-image.txt) · [首图生成回执](../2026-12-15-blackbox/logs/flyby-image.json) · [生成回执](../2026-12-15-blackbox/logs/flyby.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 11240456

条件　[first-frame](../2026-12-15-blackbox/outputs/frames/flyby.png)

**图像输入原文**

    Photograph. A rare candid 35mm production still from an original live action Hong Kong thriller. Cold blue hour just before dawn in an Asian coastal container port. Rain just stopped, silvery clouds and yellow sodium lamps reflected in dark wet asphalt, chipped concrete, real working city. View from a wet expressway parapet a few inches from the ground. At left a Rosso Corsa scarlet 1990 Ferrari F40, wedge nose with closed pop-up headlights, black belt stripe, huge integrated rectangular hoop rear wing and silver five-spoke wheels, full rigid scarlet roof, black window frame, two enclosed side windows already blasting past at 160 km/h. To the right a huge black Mercedes G63 SUV with a white broad centre hood stripe is gaining in the adjacent lane half a car length behind the red coupe, strong motion streaks on wet tarmac, headlights raking the tarmac, cranes and river at blue hour. Unretouched photographic textures, natural contrast, slight film grain. All the important details in the middle horizontal band. Widescreen. No overlays or typography.

**动态输入原文**

    The boxy black Mercedes SUV with a white stripe rushes past the scarlet Ferrari F40, overtaking it cleanly in the adjacent lane at very high speed. The camera whip-pans with the black car as it clears the red one. Long rooster tails of spray. No contact. One continuous live-action shot in real time, natural shutter blur, no cuts, no transitions, no title or captions. Authentic location audio.

<a id="src30"></a>

## 30　climb　[镜 043](storyboard.md#shot43)

[入剪文件](../2026-12-15-crossing/outputs/takes/climb.mp4) · [上游文件](../2026-12-15-crossing/outputs/takes/climb.mp4) · [第一张可查条件图](../2026-12-15-crossing/outputs/frames/climb.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 30856001 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-crossing/prompts/climb.txt) · [首图提示词](../2026-12-15-crossing/prompts/climb-image.txt) · [首图生成回执](../2026-12-15-crossing/logs/stills.out) · [生成回执](../2026-12-15-crossing/logs/climb.json) · [输入与提示词快照](../2026-12-15-crossing/logs/climb-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 915020

条件　[first-frame](../2026-12-15-crossing/outputs/frames/climb.png)

**图像输入原文**

    A candid live action 35mm frame from a prestige chase thriller. High oblique helicopter telephoto shot looking down at the backs of exactly two fast vehicles on the same curving elevated left ramp. The lead vehicle far up the ramp is a bright sunflower yellow Lamborghini Aventador SVJ with its black racing wing. One car length behind the yellow is a boxy black Mercedes G63 SUV with ONE broad white racing stripe centered along its black hood and roof, round headlights and a spare wheel on its tailgate. Orange guard rails, road over a container terminal, wet dawn road empty ahead. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Single unbroken live action movie shot, real time. A helicopter follows the two vehicles as they accelerate AWAY from camera sweeping up the elevated left ramp. Yellow coupe leads all the way. The white striped black SUV follows exactly in its tire tracks, lifting road mist. Hold both rear ends in view until the end. Consistent vehicles, identity and light, natural weight and inertia, fine photographic motion blur. No cut or transition, no slow motion, no title or graphics. Synchronous realistic location sound, no voices and no music.

<a id="src31"></a>

## 31　yellow-flat　[镜 044](storyboard.md#shot44) [镜 057](storyboard.md#shot57) [镜 104](storyboard.md#shot104)

[入剪文件](../2026-12-15-cockpit/outputs/takes/yellow-flat.mp4) · [上游文件](../2026-12-15-cockpit/outputs/takes/yellow-flat.mp4) · [第一张可查条件图](../2026-12-15-cockpit/outputs/frames/yellow-flat.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 881505 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-cockpit/prompts/yellow-flat.txt) · [首图提示词](../2026-12-15-cockpit/prompts/yellow-flat-image.txt) · [首图生成回执](../2026-12-15-cockpit/logs/yellow-flat-image.json) · [生成回执](../2026-12-15-cockpit/logs/yellow-flat.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 761505

条件　[first-frame](../2026-12-15-cockpit/outputs/frames/yellow-flat.png)

**图像输入原文**

    Original live action 35mm motion picture still, candid tense crime drama. Exterior, a hood mounted camera looking BACK through the entire front windscreen of a bright yellow Lamborghini Aventador with black and yellow sports seats. Close shot, little hood visible. In the RIGHT half of the picture a Black woman in her early thirties with tight dark cornrows, small gold hoop earrings and a bright yellow racing jacket with black trim is buckled into the driver seat directly behind a round black steering wheel, hands gripping it. The LEFT half of the picture shows the vacant passenger bucket seat, its headrest very clear. A small rearview mirror and the console are BETWEEN the two seats. The driver is close beside the right edge of the windscreen. Fast on a wet dock expressway lined with shipping containers in cool predawn blue, rows of distant sodium streetlights. Rain beads on the side glass. Conventional left-hand drive, two seats side-by-side with a single occupant. Real skin texture, troubled expression, moody natural exposure with shadow detail, gentle glass reflections, no writing, no captions, no watermark, no collage.

**动态输入原文**

    She glances sideways briefly at the other car then returns her eyes to the road, speaks calmly to her team and tries a little smile. She keeps both hands on the wheel. Continuous live action at normal speed. Camera is rigidly mounted to the car with tiny road vibration, holds the original asymmetric framing. The driver stays on the RIGHT of the image, sitting close to the side window, the empty passenger bucket seat remains visible on the LEFT, console between them. The wheel stays aligned directly with the driver. Authentic reflections, passing exterior, no zoom, no cuts, no subtitles, no score.

<a id="src32"></a>

## 32　90-choice　[镜 045](storyboard.md#shot45)

[入剪文件](../2026-12-15-redline/outputs/takes/90-choice.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/90-choice.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/90-choice.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123090 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/90-choice.txt) · [首图提示词](../2026-12-15-redline/prompts/90-choice-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/90-choice.json) · [输入与提示词快照](../2026-12-15-redline/logs/90-choice-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122090

条件　[first-frame](../2026-12-15-redline/outputs/frames/90-choice.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. From the left side of a damp port motorway, long lens three-quarter forward view of a Rosso Corsa scarlet 1990 Ferrari F40, wedge nose with closed pop-up headlights, black belt stripe, huge integrated rectangular hoop rear wing and silver five-spoke wheels alone sprinting along an elevated highway with limpid blue water, high rises and port cranes on the far shore. White lamp posts and damp road stream in motion blur. A crisp car against atmospheric reflections. Hard early light. Cold blue hour just before dawn in an Asian coastal container port. Rain just stopped, silvery clouds and yellow sodium lamps reflected in dark wet asphalt, chipped concrete, real working city. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Long fluid side pan follows the F40 fast toward the toll gantry. Its silver wheels spin and suspension flexes on uneven pavement, foreground steel posts whip by, then the Ferrari pulls ahead into a sharp curve and vanishes. Exultant echoing engine. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src33"></a>

## 33　30-under　[镜 047](storyboard.md#shot47) [镜 065](storyboard.md#shot65)

[入剪文件](../2026-12-15-redline/outputs/takes/30-under.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/30-under.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/30-under.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123030 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/30-under.txt) · [首图提示词](../2026-12-15-redline/prompts/30-under-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/30-under.json) · [输入与提示词快照](../2026-12-15-redline/logs/30-under-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122030

条件　[first-frame](../2026-12-15-redline/outputs/frames/30-under.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Ankle-height rear three-quarter tracking view just behind a Rosso Corsa scarlet 1990 Ferrari F40, wedge nose with closed pop-up headlights, black belt stripe, huge integrated rectangular hoop rear wing and silver five-spoke wheels on the wet concrete lip of an amber-lit tunnel portal. Black louvered engine cover, tall red wing and circular taillights, brilliant tunnel lamps vanishing ahead, blue rainy harbor left behind. Mild anamorphic flares. Cold blue hour just before dawn in an Asian coastal container port. Rain just stopped, silvery clouds and yellow sodium lamps reflected in dark wet asphalt, chipped concrete, real working city. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Follow bumper to bumper into the tunnel at great speed as night-blue ambient turns to pulsing amber lights flowing across the red body and tail wing. The roar doubles in volume, high harmonic V8 echo in the tunnel. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src34"></a>

## 34　charge　[镜 048](storyboard.md#shot48) [镜 087](storyboard.md#shot87)

[入剪文件](../2026-12-15-blackbox/outputs/takes/charge.mp4) · [上游文件](../2026-12-15-blackbox/outputs/takes/charge.mp4) · [第一张可查条件图](../2026-12-15-blackbox/outputs/frames/charge.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 22125978 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-blackbox/prompts/charge.txt) · [首图提示词](../2026-12-15-blackbox/prompts/charge-image.txt) · [首图生成回执](../2026-12-15-blackbox/logs/charge-image.json) · [生成回执](../2026-12-15-blackbox/logs/charge.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 11240458

条件　[first-frame](../2026-12-15-blackbox/outputs/frames/charge.png)

**图像输入原文**

    Photograph. A rare candid 35mm production still from an original live action Hong Kong thriller. Cold blue hour just before dawn in an Asian coastal container port. Rain just stopped, silvery clouds and yellow sodium lamps reflected in dark wet asphalt, chipped concrete, real working city. Straight-on ground-level shot of cars coming straight at us. Low front bumpers, headlights, windshields and drivers facing the lens. A yellow Lamborghini Aventador SVJ is racing straight at the lens, in the foreground left. Headlights on. A much smaller black Mercedes G63 SUV with a white stripe over the center of the hood follows far behind in the right lane. Huge gap, huge clouds of spray. Streaks of light from cranes on the road. Wild speed. Unretouched photographic textures, natural contrast, slight film grain. All the important details in the middle horizontal band. Widescreen. No overlays or typography.

**动态输入原文**

    Race backwards just in front of the headlights of the yellow supercar. The car darts to the left. Tyres throw vast fans of water into the air. The black Mercedes G63 with white stripe accelerates in pursuit about 30 meters back. Huge speed as streetlamps strobe past. Stay wide and low to the ground. One continuous live-action shot in real time, natural shutter blur, no cuts, no transitions, no title or captions. Authentic location audio.

<a id="src35"></a>

## 35　25-spider　[镜 050](storyboard.md#shot50) [镜 051](storyboard.md#shot51)

[入剪文件](../2026-12-15-redline/outputs/takes/25-spider.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/25-spider.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/25-spider.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123025 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/25-spider.txt) · [首图提示词](../2026-12-15-redline/prompts/25-spider-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/25-spider.json) · [输入与提示词快照](../2026-12-15-redline/logs/25-spider-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122025

条件　[first-frame](../2026-12-15-redline/outputs/frames/25-spider.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Low moving camera on a concrete multistory parking ramp, a dark graphite McLaren 720S coupe with black roof, sculpted black teardrop headlight sockets powering out around a circular down ramp, headlights lit, nose dipping, front left three quarter view with garage lamps threading along its polished grey flank. Faint tire spray, strong motion in pillars. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The dark grey McLaren darts down the tight spiralling ramp and shoots past camera, suspension squats on the gas, then whips around a corner on the way out. Brake squeak then high twin turbo spool echoing on concrete. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src36"></a>

## 36　86-lights-paint　[镜 052](storyboard.md#shot52)

[入剪文件](../2026-12-15-crossing/outputs/pass/86-lights-paint.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/86-lights.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/86-lights.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va + local-postprocess · 视频种子 26123086 · derived-name-and-record

原素材逐帧跟踪涂装合成；输入关系由输出命名和同轮记录共同支持。 原始生成提示词、首图提示词、模型和种子继承自 origin，不代表后期输出发起过新的模型请求。

[视频提示词](../2026-12-15-redline/prompts/86-lights.txt) · [首图提示词](../2026-12-15-redline/prompts/86-lights-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/86-lights.json) · [输入与提示词快照](../2026-12-15-redline/logs/86-lights-input.json) · [后期溯源证据](../2026-12-15-crossing/paint.py) · [后期溯源证据](../2026-12-15-crossing/timeline.md)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122086

条件　[first-frame](../2026-12-15-redline/outputs/frames/86-lights.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. White tunnel of strip lights in the ceiling of a port freight inspection lane, a bright sunflower-yellow Lamborghini Aventador SVJ with black rims and black rear wing on the left and a glossy jet-black current Mercedes-Benz G63, square boxy five-door SUV, round headlights, rear-mounted spare wheel on the right racing directly at camera head-on, wall of stacked shipping containers, thin sheets of thrown water and dark wet tarmac. Real high speed rig looking back at them. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    As camera races backwards the yellow Lamborghini pulls ahead, a black G63 crowds in from the side then falls back to tuck behind. Reflected white lights stream down both cars. Engines hitting the rev limit and hiss of spray. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src37"></a>

## 37　blue　[镜 054](storyboard.md#shot54) [镜 089](storyboard.md#shot89) [镜 097](storyboard.md#shot97) [镜 103](storyboard.md#shot103)

[入剪文件](../2026-12-15-cockpit/outputs/takes/blue.mp4) · [上游文件](../2026-12-15-cockpit/outputs/takes/blue.mp4) · [第一张可查条件图](../2026-12-15-cockpit/outputs/frames/blue.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 124142983 · direct-generation

直接生成底片。

[首图生成回执](../2026-12-15-cockpit/logs/blue-plan.json) · [生成回执](../2026-12-15-cockpit/logs/blue.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 124142982

条件　[first-frame](../2026-12-15-cockpit/outputs/frames/blue.png)

**图像输入原文**

    Unretouched live-action thriller still. 清晨雨后的集装箱码头，一名留黑色短寸、穿橘色内衬深蓝飞行夹克的年轻东亚男车手，系着安全带驾驶浅冰蓝色保时捷911硬顶跑车。正面透过风挡看他从受惊中回神，喘一口气，盯紧前路，简短回话，湿玻璃上掠过吊机倒影。六秒写实电影镜头。 Exterior camera braced on the hood looking back through a real two-seat car windshield. Occupant and the only steering wheel together in the RIGHT half of the image, next to the RIGHT edge of the windshield. Empty passenger bucket seat with visible headrest on the LEFT of the frame, rearview mirror and console BETWEEN the two seats. Conventional left-hand drive. Shoulder belt, real doors and pillars. Natural skin, practical lighting, 35mm cinema, no titles, no watermarks.

**动态输入原文**

    清晨雨后的集装箱码头，一名留黑色短寸、穿橘色内衬深蓝飞行夹克的年轻东亚男车手，系着安全带驾驶浅冰蓝色保时捷911硬顶跑车。正面透过风挡看他从受惊中回神，喘一口气，盯紧前路，简短回话，湿玻璃上掠过吊机倒影。六秒写实电影镜头。 Single uninterrupted real-time car-rig shot. Keep the first-frame identity, correct wheel and occupant on the RIGHT side of the frame, empty passenger seat on the LEFT. Real moving scenery, natural breath, blinking and suspension vibration. Production vehicle sound, no cuts, no score, no captions.

<a id="src38"></a>

## 38　19-block　[镜 055](storyboard.md#shot55)

[入剪文件](../2026-12-15-redline/outputs/takes/19-block.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/19-block.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/19-block.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123019 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/19-block.txt) · [首图提示词](../2026-12-15-redline/prompts/19-block-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/19-block.json) · [输入与提示词快照](../2026-12-15-redline/logs/19-block-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122019

条件　[first-frame](../2026-12-15-redline/outputs/frames/19-block.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Wheel-level tracking camera alongside a pale ice blue modern Porsche 911 Turbo S coupe with silver wheels and raised factory rear wing tearing along an elevated expressway at high speed, passing the front bumper of a glossy jet-black current Mercedes-Benz G63, square boxy five-door SUV, round headlights, rear-mounted spare wheel in the farther lane. Tight side by side composition, wet rolling wheels, concrete barriers, high rises lit in the background. Long lens road motion blur. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Tracking at speed the pale blue Porsche accelerates from alongside the black G63 into the lead, passing its front and moving ahead by several metres. The Mercedes brakes and falls back. Tires turn fast, thin water vapor catching light, flat-six clamor. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src39"></a>

## 39　bypass　[镜 056](storyboard.md#shot56) [镜 062](storyboard.md#shot62) [镜 102](storyboard.md#shot102)

[入剪文件](../2026-12-15-crossing/outputs/takes/bypass.mp4) · [上游文件](../2026-12-15-crossing/outputs/takes/bypass.mp4) · [第一张可查条件图](../2026-12-15-crossing/outputs/frames/bypass.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 30857009 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-crossing/prompts/bypass.txt) · [首图提示词](../2026-12-15-crossing/prompts/bypass-image.txt) · [首图生成回执](../2026-12-15-crossing/logs/stills.out) · [生成回执](../2026-12-15-crossing/logs/bypass.json) · [输入与提示词快照](../2026-12-15-crossing/logs/bypass-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 915027

条件　[first-frame](../2026-12-15-crossing/outputs/frames/bypass.png)

**图像输入原文**

    A candid live action 35mm frame from a prestige chase thriller. Rear chase car view of an ice blue Porsche 911 Turbo S with a small raised wing speeding toward a concrete underpass descending beneath railway tracks at an industrial container port. Twin yellow cranes and a passing freight train high over the underpass. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Single unbroken live action movie shot, real time. Follow the blue Porsche accelerating away rapidly. It ducks down under the railway bridge while the freight train crosses above, then leaps into dawn light. Firm dynamic suspension, red tail lamps breathe, tires throw rooster tails. Deep flat six engine note. Consistent vehicles, identity and light, natural weight and inertia, fine photographic motion blur. No cut or transition, no slow motion, no title or graphics. Synchronous realistic location sound, no voices and no music.

<a id="src40"></a>

## 40　crossrail　[镜 058](storyboard.md#shot58) [镜 059](storyboard.md#shot59)

[入剪文件](../2026-12-15-blackbox/outputs/takes/crossrail.mp4) · [上游文件](../2026-12-15-blackbox/outputs/takes/crossrail.mp4) · [第一张可查条件图](../2026-12-15-blackbox/outputs/frames/sprint.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 11286201 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-blackbox/prompts/crossrail.txt) · [实际条件对应的首图提示词](../2026-12-15-blackbox/prompts/sprint-image.txt) · [首图生成回执](../2026-12-15-blackbox/logs/sprint-image.json) · [生成回执](../2026-12-15-blackbox/logs/crossrail.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 11240447

条件　[first-frame](../2026-12-15-blackbox/outputs/frames/sprint.png)

**图像输入原文**

    Photograph. A rare candid 35mm production still from an original live action Hong Kong thriller. Cold blue hour just before dawn in an Asian coastal container port. Rain just stopped, silvery clouds and yellow sodium lamps reflected in dark wet asphalt, chipped concrete, real working city. Panning broadside shot of a pale ice blue modern Porsche 911 Turbo S coupe with silver wheels and raised factory rear wing in a screaming fast sliding left turn across a level railway crossing on the port highway. A red signal on the curb and striped gate still upright, freight gantry overhead. No other cars, glossy streaks of wet spray. Camera at hub height, whip-pan motion streaks, front wheels spinning. Unretouched photographic textures, natural contrast, slight film grain. All the important details in the middle horizontal band. Widescreen. No overlays or typography.

**动态输入原文**

    A blue Porsche 911 Turbo coupe moving right to left at very high speed across an industrial port railway crossing just before dawn. Side-on tracking camera. Cold blue rainy weather for the full duration. The camera races beside the blue car as the factory wheels spin and the wet asphalt streaks past. The tires bump twice over the rails as the red signal and striped post whip out of frame. Rain mist trailing both tires. It rockets on between steel cargo containers. The body stays rigid in frame and the road moves. No following car, no cut or change of light. A single live action shot.

<a id="src41"></a>

## 41　caught　[镜 060](storyboard.md#shot60)

[入剪文件](../2026-12-15-crossing/outputs/takes/caught.mp4) · [上游文件](../2026-12-15-crossing/outputs/takes/caught.mp4) · [第一张可查条件图](../2026-12-15-crossing/outputs/frames/caught.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 30857011 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-crossing/prompts/caught.txt) · [首图提示词](../2026-12-15-crossing/prompts/caught-image.txt) · [首图生成回执](../2026-12-15-crossing/logs/stills.out) · [生成回执](../2026-12-15-crossing/logs/caught.json) · [输入与提示词快照](../2026-12-15-crossing/logs/caught-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 915026

条件　[first-frame](../2026-12-15-crossing/outputs/frames/caught.png)

**图像输入原文**

    A candid live action 35mm frame from a prestige chase thriller. Low three quarter frontal view of a boxy pure black Mercedes G63 with two brilliant amber fog lights below its white headlights, black roof braking hard in a puddle to a stop at an industrial railway crossing. Two intense orange spot lights below the bumper reflecting on wet tarmac, red crossing light on a metal post at right foreground, twin chrome rails across foreground, front wheels spraying water. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Single unbroken live action movie shot, real time. The black G-Class brakes decisively to a complete stop just before the tracks, front suspension compresses, a wave of water splashes forward and settles. Camera dollies slightly left staying on the two amber spotlights, red signal reflected on the hood. Brake squeal. Consistent vehicles, identity and light, natural weight and inertia, fine photographic motion blur. No cut or transition, no slow motion, no title or graphics. Synchronous realistic location sound, no voices and no music.

<a id="src42"></a>

## 42　gate-back　[镜 061](storyboard.md#shot61)

[入剪文件](../2026-12-15-crossing/outputs/takes/gate-back.mp4) · [上游文件](../2026-12-15-crossing/outputs/takes/gate-back.mp4) · [第一张可查条件图](../2026-12-15-crossing/outputs/frames/gate-back.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 30856005 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-crossing/prompts/gate-back.txt) · [首图提示词](../2026-12-15-crossing/prompts/gate-back-image.txt) · [首图生成回执](../2026-12-15-crossing/logs/stills.out) · [生成回执](../2026-12-15-crossing/logs/gate-back.json) · [输入与提示词快照](../2026-12-15-crossing/logs/gate-back-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 915047

条件　[first-frame](../2026-12-15-crossing/outputs/frames/gate-back.png)

**图像输入原文**

    A candid live action 35mm frame from a prestige chase thriller. From just behind the rear of a black cube shaped G wagon, with a full size spare tire on its square tailgate and two small orange square decals, two red brake lights on. Ahead of us the ROAD IS BLOCKED by a passing train of rust colored freight wagons around 10 meters from the car. The train passes in front of the car. The rear of the SUV fills the left bottom foreground, dark wet roof with no marks, train fills entire upper part of image. Blinking red signal. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Single unbroken live action movie shot, real time. Black Mercedes G-Class with the spare wheel is stationary. The camera pushes forward towards its tailgate. Past it we see a speeding long train of steel freight wagons rolling across from right to left, blocking the entire road. Red railway lights flash. Tires are still. Strong clanging train sound. Consistent vehicles, identity and light, natural weight and inertia, fine photographic motion blur. No cut or transition, no slow motion, no title or graphics. Synchronous realistic location sound, no voices and no music.

<a id="src43"></a>

## 43　39-arc　[镜 063](storyboard.md#shot63) [镜 064](storyboard.md#shot64)

[入剪文件](../2026-12-15-redline/outputs/takes/39-arc.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/39-arc.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/39-arc.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123039 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/39-arc.txt) · [首图提示词](../2026-12-15-redline/prompts/39-arc-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/39-arc.json) · [输入与提示词快照](../2026-12-15-redline/logs/39-arc-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122039

条件　[first-frame](../2026-12-15-redline/outputs/frames/39-arc.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Long lens panning with a bright sunflower-yellow Lamborghini Aventador SVJ with black rims and black rear wing in the foreground going left to right at speed on a curved coastal flyover. A black G63 square SUV in pursuit just entering the curve several lengths behind. Both vehicles pointing in the same direction. Foamy sea, high rise apartments and concrete flyover in the background. Cold blue hour just before dawn in an Asian coastal container port. Rain just stopped, silvery clouds and yellow sodium lamps reflected in dark wet asphalt, chipped concrete, real working city. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Pan follows yellow Lamborghini racing hard through the decreasing radius bend, the black SUV behind rocks under braking, struggling to match its speed. Flashes of blurred foreground rails. Spray peels from each rear wheel. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src44"></a>

## 44　32-listen　[镜 066](storyboard.md#shot66) [镜 073](storyboard.md#shot73)

[入剪文件](../2026-12-15-redline/outputs/takes/32-listen.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/32-listen.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/32-listen.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123032 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/32-listen.txt) · [首图提示词](../2026-12-15-redline/prompts/32-listen-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/32-listen.json) · [输入与提示词快照](../2026-12-15-redline/logs/32-listen-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122032

条件　[first-frame](../2026-12-15-redline/outputs/frames/32-listen.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Intense closeup in side profile of a 31-year-old East Asian woman, slim oval face, short chin-length straight jet black bob with bangs, a single thin silver hoop earring and crimson leather racing jacket, ivory shirt, inside a fast moving red sports car. One hand on a black steering wheel, tight black seatbelt, eyes locked on the road, orange tunnel lights in short streaks behind her, sliver of red bucket seat. Warm reflected light with shadows falling on her expression. Inside a long slightly curving two-lane concrete undersea tunnel at night. Repeating paired warm ochre practical lamps streak overhead, blue emergency alcoves, wet black tarmac, hard compact reflections. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Tunnel lights pulse across her eyes and short black hair as she listens in terrible realization. Her jaw tightens, one slow blink, eyes stay on road. Tight interior rig, muffled low rumble, breathing and intermittent tire whine. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src45"></a>

## 45　wave　[镜 067](storyboard.md#shot67)

[入剪文件](../2026-12-15-crossing/outputs/takes/wave.mp4) · [上游文件](../2026-12-15-crossing/outputs/takes/wave.mp4) · [第一张可查条件图](../2026-12-15-crossing/outputs/frames/wave.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 30856007 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-crossing/prompts/wave.txt) · [首图提示词](../2026-12-15-crossing/prompts/wave-image.txt) · [首图生成回执](../2026-12-15-crossing/logs/stills.out) · [生成回执](../2026-12-15-crossing/logs/wave.json) · [输入与提示词快照](../2026-12-15-crossing/logs/wave-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 915034

条件　[first-frame](../2026-12-15-crossing/outputs/frames/wave.png)

**图像输入原文**

    A candid live action 35mm frame from a prestige chase thriller. Macro shot inside a speeding sports car in an amber lit road tunnel. A small black handheld digital recorder on a black dashboard, a narrow blue SD card edge in the side slot, two crisp parallel turquoise audio waveforms on a small luminous horizontal screen, amber LED. One fingertip by a small triangular playback button. Tight cinematic insert. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Single unbroken live action movie shot, real time. The fingertip taps the small playback button once and lifts clear. Two glowing tracks of audio waveforms scroll horizontally on its tiny screen. Dashboard shudders gently, passing tunnel lights make streaks. Plastic switch click, distant engine. Consistent vehicles, identity and light, natural weight and inertia, fine photographic motion blur. No cut or transition, no slow motion, no title or graphics. Synchronous realistic location sound, no voices and no music.

<a id="src46"></a>

## 46　34-rack　[镜 068](storyboard.md#shot68) [镜 075](storyboard.md#shot75)

[入剪文件](../2026-12-15-redline/outputs/takes/34-rack.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/34-rack.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/34-rack.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123034 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/34-rack.txt) · [首图提示词](../2026-12-15-redline/prompts/34-rack-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/34-rack.json) · [输入与提示词快照](../2026-12-15-redline/logs/34-rack-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122034

条件　[first-frame](../2026-12-15-redline/outputs/frames/34-rack.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Macro insert of a narrow strip of an old mechanical car radio and a small amber backlit VU needle moving behind glass in a 1990 Italian racing car. Black dash, orange reflections, dark negative space, a faint passing street light outside defocused. Shot on 100mm. Inside a long slightly curving two-lane concrete undersea tunnel at night. Repeating paired warm ochre practical lamps streak overhead, blue emergency alcoves, wet black tarmac, hard compact reflections. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The needle flicks several times as a field recording plays, lamps pass overhead rapidly and the dash vibrates at speed. Blunt transistor hiss and engine resonances. Continuous macro shot. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src47"></a>

## 47　red-flat　[镜 070](storyboard.md#shot70) [镜 076](storyboard.md#shot76)

[入剪文件](../2026-12-15-cockpit/outputs/takes/red-flat.mp4) · [上游文件](../2026-12-15-cockpit/outputs/takes/red-flat.mp4) · [第一张可查条件图](../2026-12-15-cockpit/outputs/frames/red-flat.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 881501 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-cockpit/prompts/red-flat.txt) · [首图提示词](../2026-12-15-cockpit/prompts/red-flat-image.txt) · [首图生成回执](../2026-12-15-cockpit/logs/red-flat-image.json) · [生成回执](../2026-12-15-cockpit/logs/red-flat.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 761501

条件　[first-frame](../2026-12-15-cockpit/outputs/frames/red-flat.png)

**图像输入原文**

    Original live action 35mm motion picture still, candid tense crime drama. Exterior, a hood mounted camera looking BACK through the entire front windscreen of a red Ferrari F40 with red bucket seats and a black dashboard. Close shot, little hood visible. In the RIGHT half of the picture a young adult East Asian woman with chin-length straight jet black bob, straight bangs, small silver hoop earrings, crimson leather jacket over an ivory shirt is buckled into the driver seat directly behind a round black steering wheel, hands gripping it. The LEFT half of the picture shows the vacant passenger bucket seat, its headrest very clear. A small rearview mirror and the console are BETWEEN the two seats. The driver is close beside the right edge of the windscreen. Speeding through a long underwater road tunnel. Alternating rows of warm amber overhead practical lamps, dark concrete, motion streaks in the glass. Low key amber light on her face, blue emergency lighting behind. Conventional left-hand drive, two seats side-by-side with a single occupant. Real skin texture, troubled expression, moody natural exposure with shadow detail, gentle glass reflections, no writing, no captions, no watermark, no collage.

**动态输入原文**

    She hears a devastating confession. She blinks, breath catches, lips part slightly, swallows and grips the wheel, looks straight ahead, tearful eyes then resolve. Tunnel light passes rhythmically across her face and the dark empty seat. Continuous live action at normal speed. Camera is rigidly mounted to the car with tiny road vibration, holds the original asymmetric framing. The driver stays on the RIGHT of the image, sitting close to the side window, the empty passenger bucket seat remains visible on the LEFT, console between them. The wheel stays aligned directly with the driver. Authentic reflections, passing exterior, no zoom, no cuts, no subtitles, no score.

<a id="src48"></a>

## 48　engineer　[镜 071](storyboard.md#shot71)

[入剪文件](../2026-12-15-blackbox/outputs/takes/engineer.mp4) · [上游文件](../2026-12-15-blackbox/outputs/takes/engineer.mp4) · [第一张可查条件图](../2026-12-15-blackbox/outputs/frames/engineer.png)

MiniMaxAI/MiniMax-H3 · ref2va · 视频种子 22125981 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-blackbox/prompts/engineer.txt) · [首图提示词](../2026-12-15-blackbox/prompts/engineer-image.txt) · [首图生成回执](../2026-12-15-blackbox/logs/engineer-image.json) · [生成回执](../2026-12-15-blackbox/logs/engineer.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 11240461

条件　[first-frame](../2026-12-15-blackbox/outputs/frames/engineer.png)

条件　[reference](../2026-12-15-redline/outputs/frames/06-watch.png)

**图像输入原文**

    Photograph. A rare candid 35mm production still from an original live action Hong Kong thriller. Three years earlier at the race. a stern 55-year-old man with swept back silver hair, square jaw, salt and pepper stubble, black suit and open black shirt inside a dim racing pit box wearing a very large black soundproof communications headset with boom microphone. Right profile, worrying, looking down intently at blurred race telemetry screens. Crew stand in the shadows behind him wearing dark blue polo shirts, little amber LEDs and rain streaks, lit by cold blue flickering monitors at night. Unretouched photographic textures, natural contrast, slight film grain. All the important details in the middle horizontal band. Widescreen. No overlays or typography.

**动态输入原文**

    Close on the silver-haired pit boss in black as he gives a quiet command into his radio headset, one hand pressed over the right earpiece. He looks over his shoulder nervously at the crew then composes himself, and motions for someone to cut communications. Natural handheld almost imperceptible. One continuous live-action shot in real time, natural shutter blur, no cuts, no transitions, no title or captions. Authentic location audio.

<a id="src49"></a>

## 49　37-tubepilot　[镜 072](storyboard.md#shot72) [镜 079](storyboard.md#shot79)

[入剪文件](../2026-12-15-redline/outputs/takes/37-tubepilot.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/37-tubepilot.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/37-tubepilot.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123037 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/37-tubepilot.txt) · [首图提示词](../2026-12-15-redline/prompts/37-tubepilot-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/37-tubepilot.json) · [输入与提示词快照](../2026-12-15-redline/logs/37-tubepilot-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122037

条件　[first-frame](../2026-12-15-redline/outputs/frames/37-tubepilot.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Extreme close profile of a stern 55-year-old man with swept back silver hair, square jaw, salt and pepper stubble, black suit and open black shirt in driver seat of a charcoal McLaren 720S. Amber bands of light reflected in his eyes, tight grip on the wheel, driving suit collar black, soft focus rest of dark car interior, tunnel lights streaking past. Angry, intent. Inside a long slightly curving two-lane concrete undersea tunnel at night. Repeating paired warm ochre practical lamps streak overhead, blue emergency alcoves, wet black tarmac, hard compact reflections. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The man glances sharply to one side, grits his teeth, makes a sudden steering input and looks down the road. Background speeds by as light pulses across him. Cockpit rattle, hard breathing, engine struggling for grip. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src50"></a>

## 50　finding　[镜 074](storyboard.md#shot74)

[入剪文件](../2026-12-15-blackbox/outputs/optics/finding.mp4) · [上游文件](../2026-12-15-blackbox/outputs/optics/finding.mp4) · 没有留存

本地后期输出（生成脚本/输入回执缺失） · local-postprocess-unknown · 视频种子 未知 · postprocess-missing-origin

确认是黑箱剪辑使用的后期插入镜头，但仓库内未找到该 MP4 的生成脚本、输入底片或请求回执；不以剧情描述补写提示词。

[剪辑引用](../2026-12-15-blackbox/direct.py)

**图像输入原文**

没有找到可核对的原文。

**动态输入原文**

没有找到可核对的原文。

<a id="src51"></a>

## 51　reach　[镜 077](storyboard.md#shot77)

[入剪文件](../2026-12-15-crossing/outputs/takes/reach.mp4) · [上游文件](../2026-12-15-crossing/outputs/takes/reach.mp4) · [第一张可查条件图](../2026-12-15-crossing/outputs/frames/reach.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 30856011 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-crossing/prompts/reach.txt) · [首图提示词](../2026-12-15-crossing/prompts/reach-image.txt) · [首图生成回执](../2026-12-15-crossing/logs/stills.out) · [生成回执](../2026-12-15-crossing/logs/reach.json) · [输入与提示词快照](../2026-12-15-crossing/logs/reach-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 915038

条件　[first-frame](../2026-12-15-crossing/outputs/frames/reach.png)

**图像输入原文**

    A candid live action 35mm frame from a prestige chase thriller. Back view of exactly two cars driving away into an orange-lit concrete tunnel portal. a low scarlet red Ferrari F40 with its tall integrated hoop spoiler and silver wheels leads in the right lane. a dark graphite McLaren 720S with a black roof is one length behind in the left lane, foreground, black roof. Amber light reflecting on damp road, blue dawn at the mouth. Predawn in a contemporary Asian hillside port. Rain just stopped, deep navy ambient light, scattered tungsten practical work lights, cobalt shadows, tiny beads of water, stained concrete and wet reflective asphalt. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Single unbroken live action movie shot, real time. Rush into the amber tunnel behind both supercars. Dark McLaren chases the leading red Ferrari, neither passes. Tight lower chase rig drops toward the ground at speed, wheels turning violently, powerful engine sound turning into roar under the concrete canopy. Consistent vehicles, identity and light, natural weight and inertia, fine photographic motion blur. No cut or transition, no slow motion, no title or graphics. Synchronous realistic location sound, no voices and no music.

<a id="src52"></a>

## 52　31-pursuit　[镜 078](storyboard.md#shot78)

[入剪文件](../2026-12-15-redline/outputs/takes/31-pursuit.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/31-pursuit.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/31-pursuit.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123031 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/31-pursuit.txt) · [首图提示词](../2026-12-15-redline/prompts/31-pursuit-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/31-pursuit.json) · [输入与提示词快照](../2026-12-15-redline/logs/31-pursuit-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122031

条件　[first-frame](../2026-12-15-redline/outputs/frames/31-pursuit.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Low very fast camera inches ahead of a Rosso Corsa scarlet 1990 Ferrari F40, wedge nose with closed pop-up headlights, black belt stripe, huge integrated rectangular hoop rear wing and silver five-spoke wheels, with a dark graphite McLaren 720S coupe with black roof, sculpted black teardrop headlight sockets visible behind it in the other lane. Seen from front on, the bright red nose fills right half of frame. Both cars heading the same way. Amber lamp highlights strobe on windshields, tunnel behind. Stunt driving, long exposure ground blur. Inside a long slightly curving two-lane concrete undersea tunnel at night. Repeating paired warm ochre practical lamps streak overhead, blue emergency alcoves, wet black tarmac, hard compact reflections. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Race backwards at speed as the grey McLaren gains from behind the red F40 in the next lane. Both surge, suspensions compress over an expansion joint. Long orange reflections sweep across them. Ferocious twin engine echo. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src53"></a>

## 53　35-tube　[镜 080](storyboard.md#shot80) [镜 082](storyboard.md#shot82)

[入剪文件](../2026-12-15-redline/outputs/takes/35-tube.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/35-tube.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/35-tube.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123035 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/35-tube.txt) · [首图提示词](../2026-12-15-redline/prompts/35-tube-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/35-tube.json) · [输入与提示词快照](../2026-12-15-redline/logs/35-tube-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122035

条件　[first-frame](../2026-12-15-redline/outputs/frames/35-tube.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Sudden extreme close-up from a moving wheel-mounted camera level with the left flank of a Rosso Corsa scarlet 1990 Ferrari F40, wedge nose with closed pop-up headlights, black belt stripe, huge integrated rectangular hoop rear wing and silver five-spoke wheels. Across the narrow lane the nose of a dark graphite McLaren 720S coupe with black roof, sculpted black teardrop headlight sockets edges dangerously near. Silver wheels in a blur, angled view back past the red whale tail, fast pulse of lights across the road. Inside a long slightly curving two-lane concrete undersea tunnel at night. Repeating paired warm ochre practical lamps streak overhead, blue emergency alcoves, wet black tarmac, hard compact reflections. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The dark McLaren noses up from behind, gaining fast and nearly brushing the red flank, then runs alongside with less than a foot between them. Vehicle camera stays firmly attached to the red car, with tunnel lights racing overhead and V8 whine. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src54"></a>

## 54　36-wall　[镜 081](storyboard.md#shot81) [镜 083](storyboard.md#shot83)

[入剪文件](../2026-12-15-redline/outputs/takes/36-wall.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/36-wall.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/36-wall.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123036 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/36-wall.txt) · [首图提示词](../2026-12-15-redline/prompts/36-wall-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/36-wall.json) · [输入与提示词快照](../2026-12-15-redline/logs/36-wall-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122036

条件　[first-frame](../2026-12-15-redline/outputs/frames/36-wall.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Stunt photography from low and wide behind two supercars. Rear of a Rosso Corsa scarlet 1990 Ferrari F40, wedge nose with closed pop-up headlights, black belt stripe, huge integrated rectangular hoop rear wing and silver five-spoke wheels in the right lane close to the right wall, a dark graphite McLaren 720S coupe with black roof, sculpted black teardrop headlight sockets slightly behind on its left. Parallel, facing away at high speed on wet black asphalt. Road markings vanishing to a curve, telephoto compression. Inside a long slightly curving two-lane concrete undersea tunnel at night. Repeating paired warm ochre practical lamps streak overhead, blue emergency alcoves, wet black tarmac, hard compact reflections. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    McLaren in left lane draws close to red Ferrari then nudges its left rear corner, red tail steps out and the right rear scrapes the tunnel wall in a brief shower of sparks. The red driver saves it and both race on. Loud metallic scrape and engine echo. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src55"></a>

## 55　38-daybreak　[镜 084](storyboard.md#shot84)

[入剪文件](../2026-12-15-redline/outputs/takes/38-daybreak.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/38-daybreak.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/38-daybreak.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123038 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/38-daybreak.txt) · [首图提示词](../2026-12-15-redline/prompts/38-daybreak-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/38-daybreak.json) · [输入与提示词快照](../2026-12-15-redline/logs/38-daybreak-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122038

条件　[first-frame](../2026-12-15-redline/outputs/frames/38-daybreak.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Low rear tracking view of a Rosso Corsa scarlet 1990 Ferrari F40, wedge nose with closed pop-up headlights, black belt stripe, huge integrated rectangular hoop rear wing and silver five-spoke wheels, alone at full speed right before the brilliant blue-white glowing exit portal of a long wet tunnel. Amber lights, intense blue morning beyond, last concrete columns, round tail lights catching lens. Mist kicked off tires. Inside a long slightly curving two-lane concrete undersea tunnel at night. Repeating paired warm ochre practical lamps streak overhead, blue emergency alcoves, wet black tarmac, hard compact reflections. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Rush behind the Ferrari as it rockets out from amber tunnel into intensely bright cool blue dawn on a coastal viaduct, lens briefly blooms and exposure adjusts to reveal a skyline. Echo falls away to fierce open wind. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src56"></a>

## 56　88-left　[镜 085](storyboard.md#shot85)

[入剪文件](../2026-12-15-redline/outputs/takes/88-left.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/88-left.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/88-left.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123088 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/88-left.txt) · [首图提示词](../2026-12-15-redline/prompts/88-left-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/88-left.json) · [输入与提示词快照](../2026-12-15-redline/logs/88-left-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122088

条件　[first-frame](../2026-12-15-redline/outputs/frames/88-left.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Dynamic side-on pan tightly framing a bright sunflower-yellow Lamborghini Aventador SVJ with black rims and black rear wing racing THROUGH a wet urban overpass with a glossy black Mercedes G63 accelerating behind in the next lane. At camera height a rough concrete foreground railing flickers by. Hazy city, street lights, frosty steel sky. Both vehicles going left to right, speed blur. Cold blue hour just before dawn in an Asian coastal container port. Rain just stopped, silvery clouds and yellow sodium lamps reflected in dark wet asphalt, chipped concrete, real working city. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The black SUV overtakes briefly, crowds the yellow car dangerously close against the concrete rail. The Lamborghini brakes with its nose dipping, slips neatly behind the black SUV then darts out on the other side. Race camera keeps both in frame, near miss, loud urgent brakes. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src57"></a>

## 57　yellow-across　[镜 086](storyboard.md#shot86) [镜 092](storyboard.md#shot92) [镜 101](storyboard.md#shot101)

[入剪文件](../2026-12-15-cockpit/outputs/takes/yellow-across.mp4) · [上游文件](../2026-12-15-cockpit/outputs/takes/yellow-across.mp4) · [第一张可查条件图](../2026-12-15-cockpit/outputs/frames/yellow-across.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 881508 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-cockpit/prompts/yellow-across.txt) · [首图提示词](../2026-12-15-cockpit/prompts/yellow-across-image.txt) · [首图生成回执](../2026-12-15-cockpit/logs/yellow-across-image.json) · [生成回执](../2026-12-15-cockpit/logs/yellow-across.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 761508

条件　[first-frame](../2026-12-15-cockpit/outputs/frames/yellow-across.png)

**图像输入原文**

    Original live action 35mm motion picture still, candid tense crime drama. Interior, intimate three quarter view from a camera fixed high in the passenger corner of the dashboard of a bright yellow Lamborghini Aventador with black and yellow sports seats. On the far RIGHT of the frame a Black woman in her early thirties with tight dark cornrows, small gold hoop earrings and a bright yellow racing jacket with black trim drives, shoulder close to the side window and dark door pillar. Hands on steering wheel visible low on the right, immediately below the driver. On the LEFT of the frame an unoccupied passenger bucket seat, separate headrest and inboard seat bolster in soft foreground. Dark roof lining, buckle, central divide, slanted upper door frame and side glass. Fast on a wet dock expressway lined with shipping containers in cool predawn blue, rows of distant sodium streetlights. Rain beads on the side glass. Conventional left-hand drive, two seats side-by-side with a single occupant. Real skin texture, troubled expression, moody natural exposure with shadow detail, gentle glass reflections, no writing, no captions, no watermark, no collage.

**动态输入原文**

    A worried driver listens on her earpiece. One quick glance toward the side mirror, eyes wide. She takes a sharp breath, mouths two quick words, looks back ahead then exhales in relief. Her hands remain at the wheel. The yellow car interior stays solid and the empty black and yellow passenger seat stays in the left foreground. Moving container cranes streak by in the window. Single continuous real time car rig shot. No cuts, no titles or music.

<a id="src58"></a>

## 58　28-hairpin　[镜 088](storyboard.md#shot88)

[入剪文件](../2026-12-15-redline/outputs/takes/28-hairpin.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/28-hairpin.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/28-hairpin.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123028 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/28-hairpin.txt) · [首图提示词](../2026-12-15-redline/prompts/28-hairpin-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/28-hairpin.json) · [输入与提示词快照](../2026-12-15-redline/logs/28-hairpin-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122028

条件　[first-frame](../2026-12-15-redline/outputs/frames/28-hairpin.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Stunt unit camera behind a rain splashed concrete barrier at a sharp tight urban ramp bend. a pale ice blue modern Porsche 911 Turbo S coupe with silver wheels and raised factory rear wing cornering fast, oncoming three-quarter front. Headlight reflections grow across the road, sky-blue port cranes against a high-rise city, spray rising from fast spinning wheels. Cold blue hour just before dawn in an Asian coastal container port. Rain just stopped, silvery clouds and yellow sodium lamps reflected in dark wet asphalt, chipped concrete, real working city. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Porsche brakes and slides just a little sideways around the curve, corrects and surges past. Camera follows from its nose to the tail as it accelerates away. Strong lateral load and water spray, squeal settles back into tire hiss. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src59"></a>

## 59　40-rejoin　[镜 090](storyboard.md#shot90)

[入剪文件](../2026-12-15-redline/outputs/takes/40-rejoin.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/40-rejoin.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/40-rejoin.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123040 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/40-rejoin.txt) · [首图提示词](../2026-12-15-redline/prompts/40-rejoin-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/40-rejoin.json) · [输入与提示词快照](../2026-12-15-redline/logs/40-rejoin-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122040

条件　[first-frame](../2026-12-15-redline/outputs/frames/40-rejoin.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Dynamic low camera racing just ahead of a pale ice blue modern Porsche 911 Turbo S coupe with silver wheels and raised factory rear wing and a bright sunflower-yellow Lamborghini Aventador SVJ with black rims and black rear wing side by side, both seen head on rushing down a coastal elevated roadway. Faint warm glint on sea beyond steel rail, drifting mist, a black SUV in the distance. Strong sense of speeding, wheels blurred. Cold blue hour just before dawn in an Asian coastal container port. Rain just stopped, silvery clouds and yellow sodium lamps reflected in dark wet asphalt, chipped concrete, real working city. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The yellow Lamborghini gains half a length on the ice blue 911 then both accelerate hard toward camera in formation. Camera pulls just ahead of them. Wet ground streaks by, flat six and V12 rising together. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src60"></a>

## 60　42-wedge-paint　[镜 091](storyboard.md#shot91) [镜 093](storyboard.md#shot93)

[入剪文件](../2026-12-15-crossing/outputs/pass/42-wedge-paint.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/42-wedge.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/42-wedge.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va + local-postprocess · 视频种子 26123042 · derived-name-and-record

原素材逐帧跟踪涂装合成；输入关系由输出命名和同轮记录共同支持。 原始生成提示词、首图提示词、模型和种子继承自 origin，不代表后期输出发起过新的模型请求。

[视频提示词](../2026-12-15-redline/prompts/42-wedge.txt) · [首图提示词](../2026-12-15-redline/prompts/42-wedge-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/42-wedge.json) · [输入与提示词快照](../2026-12-15-redline/logs/42-wedge-input.json) · [后期溯源证据](../2026-12-15-crossing/paint.py) · [后期溯源证据](../2026-12-15-crossing/timeline.md)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122042

条件　[first-frame](../2026-12-15-redline/outputs/frames/42-wedge.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Rear long-lens pursuit view looking down a wet port expressway with a concrete divider. Closest is the back of a glossy jet-black current Mercedes-Benz G63, square boxy five-door SUV, round headlights, rear-mounted spare wheel. Directly ahead one car length away is the back of a pale ice blue modern Porsche 911 Turbo S coupe with silver wheels and raised factory rear wing, with a bright sunflower-yellow Lamborghini Aventador SVJ with black rims and black rear wing further up the road. All face away and drive rapidly towards the same horizon. Misty wet tires. Tight road width. Cold blue hour just before dawn in an Asian coastal container port. Rain just stopped, silvery clouds and yellow sodium lamps reflected in dark wet asphalt, chipped concrete, real working city. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Race after the black G63 as it lunges toward the Porsche, the Porsche darts to one side and the G63 just misses its bumper. All three accelerate away down the same road. Hard braking, short tire chirp, brutal V8 growl. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src61"></a>

## 61　45-brake　[镜 094](storyboard.md#shot94)

[入剪文件](../2026-12-15-redline/outputs/takes/45-brake.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/45-brake.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/45-brake.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123045 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/45-brake.txt) · [首图提示词](../2026-12-15-redline/prompts/45-brake-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/45-brake.json) · [输入与提示词快照](../2026-12-15-redline/logs/45-brake-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122045

条件　[first-frame](../2026-12-15-redline/outputs/frames/45-brake.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Floor-level view from verge of an elevated road. a pale ice blue modern Porsche 911 Turbo S coupe with silver wheels and raised factory rear wing skidding in a shallow slide across wet lanes, front left and side visible, silver wheels spinning in spray, a glossy jet-black current Mercedes-Benz G63, square boxy five-door SUV, round headlights, rear-mounted spare wheel hurtling after it. Yellow crash cushions and a forked concrete median ahead. Strong foreshortening, narrow angle. Cold blue hour just before dawn in an Asian coastal container port. Rain just stopped, silvery clouds and yellow sodium lamps reflected in dark wet asphalt, chipped concrete, real working city. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The pale blue Porsche brakes hard, nose dips and back steps out. The driver catches the slide and slips away past the camera. A black SUV following too fast locks its brakes in a wave of road spray. One continuous pan, tires squeal. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src62"></a>

## 62　hit　[镜 095](storyboard.md#shot95)

[入剪文件](../2026-12-15-recast/impact/outputs/hit.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/46-hit.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/46-hit.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va + local-postprocess · 视频种子 26123046 · derived-recorded-chain

在黑箱刚体碎片版本上做局部碰撞增强与重编码；未重新调用生成模型。 原始生成提示词、首图提示词、模型和种子继承自 origin，不代表后期输出发起过新的模型请求。

[视频提示词](../2026-12-15-redline/prompts/46-hit.txt) · [首图提示词](../2026-12-15-redline/prompts/46-hit-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/46-hit.json) · [输入与提示词快照](../2026-12-15-redline/logs/46-hit-input.json) · [后期溯源证据](../2026-12-15-recast/impact/render.json) · [后期溯源证据](../2026-12-15-recast/impact/refine-impact.py) · [后期溯源证据](../2026-12-15-blackbox/impact/README.md)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122046

条件　[first-frame](../2026-12-15-redline/outputs/frames/46-hit.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Practical car stunt on a wet port highway, long lens from behind a safety barrier. A speeding black Mercedes G63 five-door square offroad truck, three-quarter front view facing right, skidding at an angle towards a yellow steel crash cushion at the end of a concrete divider on the right. A gap of two meters still visible. Square nose and round headlights, spray, no pedestrians. Grey cranes and dark buildings. Cold blue hour just before dawn in an Asian coastal container port. Rain just stopped, silvery clouds and yellow sodium lamps reflected in dark wet asphalt, chipped concrete, real working city. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The black Mercedes slams its front right corner into the yellow crash barrier at speed. In one explosive impact hood folds, headlight bursts, right front tire collapses under the body, back end pitches upwards and swings out hard. Fragments shoot forward on wet road. Fast sharp heavy collision, no flames, realistic steel shearing. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src63"></a>

## 63　roll　[镜 096](storyboard.md#shot96) [镜 098](storyboard.md#shot98)

[入剪文件](../2026-12-15-recast/impact/outputs/roll.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/47-roll.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/47-roll.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va + local-postprocess · 视频种子 26123047 · derived-recorded-chain

刚体碎片、车身条纹重投影及局部碰撞增强；未重新调用生成模型。 原始生成提示词、首图提示词、模型和种子继承自 origin，不代表后期输出发起过新的模型请求。

[视频提示词](../2026-12-15-redline/prompts/47-roll.txt) · [首图提示词](../2026-12-15-redline/prompts/47-roll-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/47-roll.json) · [输入与提示词快照](../2026-12-15-redline/logs/47-roll-input.json) · [后期溯源证据](../2026-12-15-recast/impact/render.json) · [后期溯源证据](../2026-12-15-recast/impact/refine-impact.py) · [后期溯源证据](../2026-12-15-blackbox/bands.py) · [后期溯源证据](../2026-12-15-blackbox/impact/README.md)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122047

条件　[first-frame](../2026-12-15-redline/outputs/frames/47-roll.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Real stunt shot of a badly damaged black Mercedes G63 SUV with a folded hood and torn front right corner tipping up onto two wheels from hitting a yellow road divider on a wet elevated port roadway at speed. Front three quarter view, glass and yellow fragments suspended in motion, roadway rushing below, massive concrete piers and harbor cranes in soft focus. Authentic dented metal. Cold blue hour just before dawn in an Asian coastal container port. Rain just stopped, silvery clouds and yellow sodium lamps reflected in dark wet asphalt, chipped concrete, real working city. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The wrecked G63 slams onto its side, rolls heavily onto its roof under momentum, windows shatter and bits of trim slide over road. Camera pans with it as friction grinds its speed away in a short trail of sparks. Oppressive weight and realistic angular momentum. Metal crunch and glass tinkle. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src64"></a>

## 64　wreck　[镜 099](storyboard.md#shot99) [镜 100](storyboard.md#shot100)

[入剪文件](../2026-12-15-recast/outputs/takes/wreck.mp4) · [上游文件](../2026-12-15-recast/outputs/takes/wreck.mp4) · [第一张可查条件图](../2026-12-15-recast/outputs/frames/wreck.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 23521517 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-recast/prompts/wreck.txt) · [首图提示词](../2026-12-15-recast/prompts/wreck-image.txt) · [首图生成回执](../2026-12-15-recast/logs/camera.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 23121517

条件　[first-frame](../2026-12-15-recast/outputs/frames/wreck.png)

**图像输入原文**

    Photochemical live-action anamorphic action thriller, practical stunt photography, beautiful finely textured real materials, road spray, cinematic lighting and real lens imperfections. Single wide full-bleed movie frame. Key action in the middle horizontal strip. No caption, text, watermark or borders. Overcast early dawn on a wet empty container terminal service road, grey steel cranes. Immediate aftermath of a violent roll over. A completely UPSIDE DOWN black Mercedes G63 square SUV with a single narrow white centre racing stripe, resting on its buckled roof on the wet road beside yellow concrete barriers. Four intact muddy tires pointing skywards, front left wheel twisted at an angle. The front sheet metal severely crushed, headlights smashed, broken safety glass, torn bodywork, a broken bumper piece in the foreground, fine pale mist, no fire. Low wide photograph.

**动态输入原文**

    The inverted wrecked SUV stays completely still, wheels spin down. A loose piece of the broken bumper skitters along the wet ground towards the camera. Thin dust drifts in the distance. Small shards of glass come to rest in the puddles. Camera slowly edges forward. No fire or explosion. One single continuous live-action real-time shot. No speed ramping, camera cuts or transitions. No writing. Authentic shutter blur and believable dynamics.

<a id="src65"></a>

## 65　53-escape　[镜 105](storyboard.md#shot105) [镜 111](storyboard.md#shot111)

[入剪文件](../2026-12-15-redline/outputs/takes/53-escape.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/53-escape.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/53-escape.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123053 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/53-escape.txt) · [首图提示词](../2026-12-15-redline/prompts/53-escape-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/53-escape.json) · [输入与提示词快照](../2026-12-15-redline/logs/53-escape-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122053

条件　[first-frame](../2026-12-15-redline/outputs/frames/53-escape.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Camera at high speed just behind a pale ice blue modern Porsche 911 Turbo S coupe with silver wheels and raised factory rear wing on left and a bright sunflower-yellow Lamborghini Aventador SVJ with black rims and black rear wing on right accelerating away in formation, rear wings in silhouette, red tail lights reflected in the roadway. Two orange port cranes frame a very large distant cable stayed bridge over the sea. Horizon growing pale gold. Cold blue hour just before dawn in an Asian coastal container port. Rain just stopped, silvery clouds and yellow sodium lamps reflected in dark wet asphalt, chipped concrete, real working city. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Camera tracks as the two sports cars carve round a wide right bend and race towards the bridge, thinning mist behind them. Yellow car edges ahead of the blue car. Strong side wind and dual engine surge. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src66"></a>

## 66　wake　[镜 106](storyboard.md#shot106) [镜 110](storyboard.md#shot110)

[入剪文件](../2026-12-15-blackbox/outputs/optics/wake.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/55-backlight.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/55-backlight.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va + local-postprocess · 视频种子 26123055 · derived-recorded

程序化三维高斯尾流/水雾曝光合成。 原始生成提示词、首图提示词、模型和种子继承自 origin，不代表后期输出发起过新的模型请求。

[视频提示词](../2026-12-15-redline/prompts/55-backlight.txt) · [首图提示词](../2026-12-15-redline/prompts/55-backlight-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/55-backlight.json) · [输入与提示词快照](../2026-12-15-redline/logs/55-backlight-input.json) · [后期溯源证据](../2026-12-15-blackbox/logs/wake-optics.json) · [后期溯源证据](../2026-12-15-blackbox/spray.py)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122055

条件　[first-frame](../2026-12-15-redline/outputs/frames/55-backlight.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Low rear view from chase car, filling frame with a Rosso Corsa scarlet 1990 Ferrari F40, wedge nose with closed pop-up headlights, black belt stripe, huge integrated rectangular hoop rear wing and silver five-spoke wheels accelerating along a cable-stayed bridge over open sea in hazy first sunlight. Classic Ferrari F40 four round tail lights, triple center exhaust, dark louvered deck. Bright white cables reflecting down red paint, pale golden spray. Dramatic glints, rapid wheel rotation. First pale apricot sunrise after rain in a busy Pacific container port. Damp asphalt, raw steel and concrete, ocean mist, peach sidelight, blue hills in haze, subtle lens flare. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Camera surges up close to the bumper, then the F40 suddenly downshifts and pulls hard away under the cable tower, roaring fast and sending up a fine mist. Low rumble of expansion joints felt in camera. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src67"></a>

## 67　83-drive　[镜 107](storyboard.md#shot107) [镜 124](storyboard.md#shot124)

[入剪文件](../2026-12-15-redline/outputs/takes/83-drive.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/83-drive.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/83-drive.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123083 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/83-drive.txt) · [首图提示词](../2026-12-15-redline/prompts/83-drive-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/83-drive.json) · [输入与提示词快照](../2026-12-15-redline/logs/83-drive-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122083

条件　[first-frame](../2026-12-15-redline/outputs/frames/83-drive.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Real interior of a 1990 Italian sports car at speed, black taut headliner, dark dashboard and visible black A pillar, framed from the passenger seat. Very close face of a 31-year-old East Asian woman, slim oval face, short chin-length straight jet black bob with bangs, a single thin silver hoop earring and crimson leather racing jacket, ivory shirt at the wheel, small silver hoop earring, black seat belt. Her eyes fixed intently down the road. Glancing white cable shadows through her side window, a tight dark shot, warm light, 85mm. First pale apricot sunrise after rain in a busy Pacific container port. Damp asphalt, raw steel and concrete, ocean mist, peach sidelight, blue hills in haze, subtle lens flare. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    She takes a steadying breath, checks her side mirror then commits to the overtake, leans into the wheel. Fast rhythmic shadows cross her eyes. Powerful engine and faint cabin vibrations. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src68"></a>

## 68　chase　[镜 108](storyboard.md#shot108) [镜 109](storyboard.md#shot109)

[入剪文件](../2026-12-15-recast/outputs/takes/chase.mp4) · [上游文件](../2026-12-15-recast/outputs/takes/chase.mp4) · [第一张可查条件图](../2026-12-15-recast/outputs/frames/chase.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 23521513 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-recast/prompts/chase.txt) · [首图提示词](../2026-12-15-recast/prompts/chase-image.txt) · [首图生成回执](../2026-12-15-recast/logs/camera.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 23121513

条件　[first-frame](../2026-12-15-recast/outputs/frames/chase.png)

**图像输入原文**

    Photochemical live-action anamorphic action thriller, practical stunt photography, beautiful finely textured real materials, road spray, cinematic lighting and real lens imperfections. Single wide full-bleed movie frame. Key action in the middle horizontal strip. No caption, text, watermark or borders. Early sunrise in a working container harbour, calm pale gold sunlight from the right across wet asphalt, industrial cranes and grey mountains far away, pale blue shadows. Long-lens pursuit shot from the front, in the left lane a classic scarlet 1990 Ferrari F40 hardtop with a rigid solid red roof, black belt stripe, low wedge, silver five-spoke rims and tall integrated rectangular red rear hoop wing speeds straight at us, 25 metres behind a dark graphite grey McLaren 720S coupe, low mid-engine British sports car with characteristic split headlight intakes is rapidly catching up. Both cars on a soaring cable-stayed harbour bridge. The red car fills a third of the frame, wet pavement racing beneath, bridge cables sweep past.

**动态输入原文**

    Rolling camera retreats just ahead of the red Ferrari. The same two sports cars scream straight along the bridge at extreme speed, the graphite sports car closing the gap, never overtaking. Guardrails streak past. Churning road spray. One single continuous live-action real-time shot. No speed ramping, camera cuts or transitions. No writing. Authentic shutter blur and believable dynamics.

<a id="src69"></a>

## 69　wing　[镜 112](storyboard.md#shot112) [镜 118](storyboard.md#shot118)

[入剪文件](../2026-12-15-recast/outputs/takes/wing.mp4) · [上游文件](../2026-12-15-recast/outputs/takes/wing.mp4) · [第一张可查条件图](../2026-12-15-recast/outputs/frames/wing.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 23521529 · direct-generation

直接生成底片。仓库未找到首图提示词；相应字段保持空值。

[视频提示词](../2026-12-15-recast/prompts/wing.txt) · [条件抽帧来源](../2026-12-15-redline/outputs/takes/53-escape.mp4) · [条件来源证据](../2026-12-15-recast/README.md)

条件　[first-frame](../2026-12-15-recast/outputs/frames/wing.png)

**图像输入原文**

没有找到可核对的原文。

**动态输入原文**

    Low tracking pursuit camera glued just behind these two racing cars. The same ice blue Porsche 911 with the thin horizontal red taillight stays in the LEFT lane and the yellow Lamborghini Aventador stays on its RIGHT. They blast forward together onto the on-ramp of the long cable-stayed bridge visible ahead. The blue Porsche accelerates ahead. Extreme speed, fast parallax, thin tyre spray, natural sunlight. No contact. No other vehicles. Unbroken cinematic take, no cuts. Keep the cars driving away from the camera.

<a id="src70"></a>

## 70　58-switch　[镜 113](storyboard.md#shot113) [镜 114](storyboard.md#shot114)

[入剪文件](../2026-12-15-redline/outputs/takes/58-switch.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/58-switch.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/58-switch.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123058 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/58-switch.txt) · [首图提示词](../2026-12-15-redline/prompts/58-switch-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/58-switch.json) · [输入与提示词快照](../2026-12-15-redline/logs/58-switch-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122058

条件　[first-frame](../2026-12-15-redline/outputs/frames/58-switch.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Dense long telephoto view looking back along the deck of a white cable bridge. a dark graphite McLaren 720S coupe with black roof, sculpted black teardrop headlight sockets rushing towards camera in foreground, and a pale ice blue modern Porsche 911 Turbo S coupe with silver wheels and raised factory rear wing closing fast on its left, with a bright sunflower-yellow Lamborghini Aventador SVJ with black rims and black rear wing coming up behind it on right. Sea haze and bridge suspension cables receding behind them, hard wet reflections. Action approaching head-on. First pale apricot sunrise after rain in a busy Pacific container port. Damp asphalt, raw steel and concrete, ocean mist, peach sidelight, blue hills in haze, subtle lens flare. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Porsche and yellow Lamborghini rush up on either side of the grey McLaren and close in to run abreast, the camera stays ahead and shakes as they all race over a bump. Multiple engines in harmony, deep wind rumble. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src71"></a>

## 71　split　[镜 115](storyboard.md#shot115) [镜 116](storyboard.md#shot116) [镜 117](storyboard.md#shot117)

[入剪文件](../2026-12-15-recast/outputs/takes/split.mp4) · [上游文件](../2026-12-15-recast/outputs/takes/split.mp4) · [第一张可查条件图](../2026-12-15-recast/outputs/frames/fork.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 23521528 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-recast/prompts/split.txt) · [实际条件对应的首图提示词](../2026-12-15-recast/prompts/fork-image.txt) · [首图生成回执](../2026-12-15-recast/logs/camera.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 23121510

条件　[first-frame](../2026-12-15-recast/outputs/frames/fork.png)

**图像输入原文**

    Photochemical live-action anamorphic action thriller, practical stunt photography, beautiful finely textured real materials, road spray, cinematic lighting and real lens imperfections. Single wide full-bleed movie frame. Key action in the middle horizontal strip. No caption, text, watermark or borders. Early sunrise in a working container harbour, calm pale gold sunlight from the right across wet asphalt, industrial cranes and grey mountains far away, pale blue shadows. Aerial view looking forward along an elevated highway splitting into a main bridge on the left and a separate single lane descending off-ramp on the right, with a long triangular striped gore separating the two. On the right exit a tiny classic scarlet 1990 Ferrari F40 hardtop with a rigid solid red roof, black belt stripe, low wedge, silver five-spoke rims and tall integrated rectangular red rear hoop wing already travelling away, on the left main span one dark graphite grey McLaren 720S coupe, low mid-engine British sports car with characteristic split headlight intakes is passing the point of no return. The cars are seen FROM BEHIND. The two roads are separated by safety barriers. Both cars drive AWAY from camera.

**动态输入原文**

    A high-speed road chase. From the FIRST second, the scarlet F40 swerves sharply to the right, follows a hard right EXIT off the bridge and DISAPPEARS out of the RIGHT EDGE OF FRAME. The dark graphite McLaren goes STRAIGHT. The follow camera stays with the McLaren as the ONLY car in view for the rest of the shot. Left-hand main highway with a concrete crash barrier on the right, cars separate. Single continuous tracking take. No cuts, no titles, practical live-action, beautiful realistic photography.

<a id="src72"></a>

## 72　clear　[镜 119](storyboard.md#shot119)

[入剪文件](../2026-12-15-crossing/outputs/takes/clear.mp4) · [上游文件](../2026-12-15-crossing/outputs/takes/clear.mp4) · [第一张可查条件图](../2026-12-15-crossing/outputs/frames/clear.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 30857012 · direct-generation

直接生成底片。仓库未找到首图提示词；相应字段保持空值。

[视频提示词](../2026-12-15-crossing/prompts/clear.txt) · [生成回执](../2026-12-15-crossing/logs/clear.json) · [输入与提示词快照](../2026-12-15-crossing/logs/clear-input.json) · [条件抽帧来源](../2026-12-15-redline/outputs/takes/58-switch.mp4) · [条件来源证据](../2026-12-15-crossing/README.md)

条件　[first-frame](../2026-12-15-crossing/outputs/frames/clear.png)

**图像输入原文**

没有找到可核对的原文。

**动态输入原文**

    Single uninterrupted live action high speed tracking shot. Camera is moving backwards extremely fast looking at the three ONCOMING cars. The DARK GRAY sports car in the middle slams on the brakes and RAPIDLY recedes into the distance. BOTH flanking cars, light blue on the left and bright yellow on the right, surge much faster, sweep past the slowing gray car and then rocket OUT OF FRAME past the camera at the left and right edges. Camera continues pulling away from the smaller and smaller dark gray McLaren alone far behind, it slews a little on wet asphalt. Preserve the exact same car colors and models and bridge environment throughout, charge straight, amazing realistic speed. No accident, no contact, no additional cars. No cuts. Sound of three engines tearing past, braking tire skitter and water hiss. No music or speech.

<a id="src73"></a>

## 73　64-wait　[镜 120](storyboard.md#shot120)

[入剪文件](../2026-12-15-redline/outputs/takes/64-wait.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/64-wait.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/64-wait.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 26123064 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/64-wait.txt) · [首图提示词](../2026-12-15-redline/prompts/64-wait-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/64-wait.json) · [输入与提示词快照](../2026-12-15-redline/logs/64-wait-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122064

条件　[first-frame](../2026-12-15-redline/outputs/frames/64-wait.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. A 42 year old East Asian woman investigative photojournalist in a clean ivory trench coat, black hair in a low ponytail, black professional camera on a strap across her chest. Waiting near the gangway of a large white passenger ferry, facing the pier, the sea breeze lifting her coat. Anxious and watchful, medium 50mm. First pale apricot sunrise after rain in a busy Pacific container port. Damp asphalt, raw steel and concrete, ocean mist, peach sidelight, blue hills in haze, subtle lens flare. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The reporter looks up in relief as an engine gets closer, lowers her black camera and walks urgently forward into the breeze. Ferry horn trails off, water and fast footsteps. Gentle handheld camera. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src74"></a>

## 74　dock　[镜 121](storyboard.md#shot121) [镜 123](storyboard.md#shot123)

[入剪文件](../2026-12-15-blackbox/outputs/takes/dock.mp4) · [上游文件](../2026-12-15-blackbox/outputs/takes/dock.mp4) · [第一张可查条件图](../2026-12-15-blackbox/outputs/frames/dock.png)

MiniMaxAI/MiniMax-H3 · ref2va · 视频种子 22125977 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-blackbox/prompts/dock.txt) · [首图提示词](../2026-12-15-blackbox/prompts/dock-image.txt) · [首图生成回执](../2026-12-15-blackbox/logs/dock-image.json) · [生成回执](../2026-12-15-blackbox/logs/dock.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 11240457

条件　[first-frame](../2026-12-15-blackbox/outputs/frames/dock.png)

条件　[reference](../2026-12-15-redline/outputs/frames/55-backlight.png)

**图像输入原文**

    Photograph. A rare candid 35mm production still from an original live action Hong Kong thriller. First pale apricot sunrise after rain in a busy Pacific container port. Damp asphalt, raw steel and concrete, ocean mist, peach sidelight, blue hills in haze, subtle lens flare. Rear view from a chase camera directly behind a single a Rosso Corsa scarlet 1990 Ferrari F40, wedge nose with closed pop-up headlights, black belt stripe, huge integrated rectangular hoop rear wing and silver five-spoke wheels, full rigid scarlet roof, black window frame, two enclosed side windows, showing its four round red tail lights and the black mesh on the back. Thundering down the center lane between two rows of crash barriers at the harbor. A large white ferry at the end of the road ahead of the car, glinting in haze, sea on one side. Unretouched photographic textures, natural contrast, slight film grain. All the important details in the middle horizontal band. Widescreen. No overlays or typography.

**动态输入原文**

    Race forward with the scarlet Ferrari F40 on its final approach to the ferry terminal. This is a high-speed tracking shot looking straight at the huge red fixed wing and four tail lamps from behind. Wet road markings streak under us as the car races away between the barriers, perfectly centered in the lane. Growing ferry ahead. One continuous live-action shot in real time, natural shutter blur, no cuts, no transitions, no title or captions. Authentic location audio.

<a id="src75"></a>

## 75　62-siren　[镜 122](storyboard.md#shot122)

[入剪文件](../2026-12-15-redline/outputs/takes/62-siren.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/62-siren.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/62-siren.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 26123062 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/62-siren.txt) · [首图提示词](../2026-12-15-redline/prompts/62-siren-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/62-siren.json) · [输入与提示词快照](../2026-12-15-redline/logs/62-siren-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122062

条件　[first-frame](../2026-12-15-redline/outputs/frames/62-siren.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Long view from the damp quay at a working Asian ferry terminal, a large white passenger ferry with a blue stripe moored beside a chipped concrete wharf, thick mooring rope and bollard crossing the foreground, open gangway, small distant crew preparing to board. Early sea mist, sun reflected from white superstructure and rippling blue water. Filmic 65mm. First pale apricot sunrise after rain in a busy Pacific container port. Damp asphalt, raw steel and concrete, ocean mist, peach sidelight, blue hills in haze, subtle lens flare. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Camera moves briskly along the quay railing as crew members haul in a wet rope, a flock of gulls takes off into frame. The white ferry sounds its deep resonant departure horn and water churns behind the hull. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src76"></a>

## 76　brakes　[镜 125](storyboard.md#shot125) [镜 126](storyboard.md#shot126)

[入剪文件](../2026-12-15-recast/outputs/takes/brakes.mp4) · [上游文件](../2026-12-15-recast/outputs/takes/brakes.mp4) · [第一张可查条件图](../2026-12-15-recast/outputs/frames/brakes.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 23521514 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-recast/prompts/brakes.txt) · [首图提示词](../2026-12-15-recast/prompts/brakes-image.txt) · [首图生成回执](../2026-12-15-recast/logs/camera.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 23121514

条件　[first-frame](../2026-12-15-recast/outputs/frames/brakes.png)

**图像输入原文**

    Photochemical live-action anamorphic action thriller, practical stunt photography, beautiful finely textured real materials, road spray, cinematic lighting and real lens imperfections. Single wide full-bleed movie frame. Key action in the middle horizontal strip. No caption, text, watermark or borders. Early sunrise in a working container harbour, calm pale gold sunlight from the right across wet asphalt, industrial cranes and grey mountains far away, pale blue shadows. Extreme close film still from waist height looking down across the wet concrete quay at the REAR of a classic scarlet 1990 Ferrari F40 hardtop with a rigid solid red roof, black belt stripe, low wedge, silver five-spoke rims and tall integrated rectangular red rear hoop wing. Four round red tail lamps illuminated beneath its wing, dark rear mesh grille and triple exhaust. The white hull of a large ferry in the background, out of focus. The wheel rims are out of the frame.

**动态输入原文**

    Close tracking shot on the Ferrari F40 rear wing and four round tail lamps. Brake lights suddenly blaze, engine settles to a rumble and the car stops next to the ferry. Camera eases to a natural stop, steam drifting past. One single continuous live-action real-time shot. No speed ramping, camera cuts or transitions. No writing. Authentic shutter blur and believable dynamics.

<a id="src77"></a>

## 77　67-breath　[镜 127](storyboard.md#shot127) [镜 129](storyboard.md#shot129) [镜 136](storyboard.md#shot136)

[入剪文件](../2026-12-15-redline/outputs/takes/67-breath.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/67-breath.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/67-breath.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 26123067 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/67-breath.txt) · [首图提示词](../2026-12-15-redline/prompts/67-breath-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/67-breath.json) · [输入与提示词快照](../2026-12-15-redline/logs/67-breath-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122067

条件　[first-frame](../2026-12-15-redline/outputs/frames/67-breath.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Intimate unposed close profile of a 31-year-old East Asian woman, slim oval face, short chin-length straight jet black bob with bangs, a single thin silver hoop earring and crimson leather racing jacket, ivory shirt, standing on an ocean pier looking out at a big departing white ferry over her shoulder. Backlit by a low hazy sun, sea wind in her bob, a faint tear on her cheek, no makeup glamour. Real skin texture. Soft 85mm shallow focus and glints off waves. First pale apricot sunrise after rain in a busy Pacific container port. Damp asphalt, raw steel and concrete, ocean mist, peach sidelight, blue hills in haze, subtle lens flare. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    A breeze lifts her hair. She takes a breath, blinks away a tear and slowly lets herself smile with relief as she watches the ship. Quiet handheld drift close to her eyes. Seagulls and distant water. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src78"></a>

## 78　66-pass　[镜 128](storyboard.md#shot128)

[入剪文件](../2026-12-15-redline/outputs/takes/66-pass.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/66-pass.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/66-pass.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 26123066 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/66-pass.txt) · [首图提示词](../2026-12-15-redline/prompts/66-pass-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/66-pass.json) · [输入与提示词快照](../2026-12-15-redline/logs/66-pass-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122066

条件　[first-frame](../2026-12-15-redline/outputs/frames/66-pass.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Extreme close insert of an East Asian woman’s right hand with crimson leather jacket cuff holding a tiny blue SD memory card between finger and thumb a few inches over a second woman’s open bare palm with a white trench coat sleeve. Warm natural sunlight, sea water glinting and white ferry at a dock blurred into bokeh. No faces, hands only. First pale apricot sunrise after rain in a busy Pacific container port. Damp asphalt, raw steel and concrete, ocean mist, peach sidelight, blue hills in haze, subtle lens flare. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Her fingers place the tiny blue memory card into the open other palm then release it, the receiving fingers close gently over it. Focus travels with the little card, skin and fabric textures, soft sounds of breath, sea and gulls. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src79"></a>

## 79　69-team　[镜 130](storyboard.md#shot130) [镜 134](storyboard.md#shot134)

[入剪文件](../2026-12-15-redline/outputs/takes/69-team.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/69-team.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/69-team.png)

MiniMaxAI/MiniMax-H3（ComfyUI fl2va 工作流） · fl2va · 视频种子 26123069 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/69-team.txt) · [首图提示词](../2026-12-15-redline/prompts/69-team-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/69-team.json) · [输入与提示词快照](../2026-12-15-redline/logs/69-team-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122069

条件　[first-frame](../2026-12-15-redline/outputs/frames/69-team.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. Quiet candid wide shot on the edge of an industrial pier, seen from behind three friends side by side looking out at the sea. Center is a 31-year-old East Asian woman, slim oval face, short chin-length straight jet black bob with bangs, a single thin silver hoop earring and crimson leather racing jacket, ivory shirt, left is a 29-year-old East Asian man with close buzz cut hair and faint mustache, wearing a petrol-blue satin bomber jacket with orange collar lining, right is a 32-year-old Black woman with tight black cornrow braids pulled back, small gold hoop earrings and a yellow racing jacket with narrow black stripes. Their sports cars are partially visible at the edges. Low morning sun, white ferry receding into sea haze. 50mm shot, human scale, people in center. First pale apricot sunrise after rain in a busy Pacific container port. Damp asphalt, raw steel and concrete, ocean mist, peach sidelight, blue hills in haze, subtle lens flare. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    Three exhausted friends stand shoulder to shoulder at the water. The man in blue rests his hand reassuringly on the red jacket woman’s shoulder as the yellow jacket woman leans close. They look out to sea. Wind and waves, slow intimate camera. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src80"></a>

## 80　68-wake　[镜 131](storyboard.md#shot131)

[入剪文件](../2026-12-15-redline/outputs/takes/68-wake.mp4) · [上游文件](../2026-12-15-redline/outputs/takes/68-wake.mp4) · [第一张可查条件图](../2026-12-15-redline/outputs/frames/68-wake.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 26123068 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-redline/prompts/68-wake.txt) · [首图提示词](../2026-12-15-redline/prompts/68-wake-image.txt) · [首图生成回执](../2026-12-15-redline/logs/generation.json) · [生成回执](../2026-12-15-redline/logs/68-wake.json) · [输入与提示词快照](../2026-12-15-redline/logs/68-wake-input.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 26122068

条件　[first-frame](../2026-12-15-redline/outputs/frames/68-wake.png)

**图像输入原文**

    An unretouched live action frame from an original high budget 35mm crime thriller. High wide view from a harbor crane of a white passenger ferry with a navy blue stripe moving out across the glittering channel in a Pacific hillside port, clear white wake trailing from the stern. Distant container cranes in peach haze, swarming gulls, long shadows, low hazy sun. 35mm, balanced composition. First pale apricot sunrise after rain in a busy Pacific container port. Damp asphalt, raw steel and concrete, ocean mist, peach sidelight, blue hills in haze, subtle lens flare. Real physical locations and vehicles, weathered detail, subtle film grain, photographic light rolloff, anamorphic widescreen, natural human anatomy. Main action centered vertically. No lettering overlays, no watermarks, no split screen, no illustration or 3D render.

**动态输入原文**

    The camera glides slowly left following the departing ferry as it carves a curling wake of foam into the bay, gulls glide past and a deep distant horn fades into the breeze. One uninterrupted live-action tracking shot in real time with natural motion blur and grounded weight. Keep the exact starting vehicle shapes, colors, people and environment. Diegetic production sound only, no score, no captions, no transition, no cuts.

<a id="src81"></a>

## 81　press　[镜 133](storyboard.md#shot133) [镜 135](storyboard.md#shot135)

[入剪文件](../2026-12-15-blackbox/outputs/takes/press.mp4) · [上游文件](../2026-12-15-blackbox/outputs/takes/press.mp4) · [第一张可查条件图](../2026-12-15-blackbox/outputs/frames/press.png)

MiniMaxAI/MiniMax-H3 · fl2va · 视频种子 22125963 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-blackbox/prompts/press.txt) · [首图提示词](../2026-12-15-blackbox/prompts/press-image.txt) · [首图生成回执](../2026-12-15-blackbox/logs/press-image.json) · [生成回执](../2026-12-15-blackbox/logs/press.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 11240443

条件　[first-frame](../2026-12-15-blackbox/outputs/frames/press.png)

**图像输入原文**

    Photograph. A rare candid 35mm production still from an original live action Hong Kong thriller. First pale apricot sunrise after rain in a busy Pacific container port. Damp asphalt, raw steel and concrete, ocean mist, peach sidelight, blue hills in haze, subtle lens flare. Waist up portrait of an East Asian woman journalist age 39 with long black hair tied in a ponytail, ivory white trenchcoat, black in-ear monitor, speaking into a handheld black foam microphone at the railing of a white ferry. A blurred professional TV camera at the left edge. A look of grave urgency, salt wind in her hair, city and sea behind. Unretouched photographic textures, natural contrast, slight film grain. All the important details in the middle horizontal band. Widescreen. No overlays or typography.

**动态输入原文**

    The reporter lifts her eyes to the lens from her notes, speaks steadily into the microphone. A gust of wind whips loose strands of black hair and her coat collar. Ocean and a white ferry behind. Very gentle push-in. Keep her centered. One continuous live-action shot in real time, natural shutter blur, no cuts, no transitions, no title or captions. Authentic location audio.

<a id="src82"></a>

## 82　memory　[镜 137](storyboard.md#shot137)

[入剪文件](../2026-12-15-blackbox/outputs/takes/memory.mp4) · [上游文件](../2026-12-15-blackbox/outputs/takes/memory.mp4) · [第一张可查条件图](../2026-12-15-blackbox/outputs/frames/memory.png)

MiniMaxAI/MiniMax-H3 · ref2va · 视频种子 22125969 · direct-generation

直接生成底片。

[视频提示词](../2026-12-15-blackbox/prompts/memory.txt) · [首图提示词](../2026-12-15-blackbox/prompts/memory-image.txt) · [首图生成回执](../2026-12-15-blackbox/logs/memory-image.json) · [生成回执](../2026-12-15-blackbox/logs/memory.json)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 11240449

条件　[first-frame](../2026-12-15-blackbox/outputs/frames/memory.png)

条件　[reference](../2026-12-15-blackbox/outputs/frames/father.png)

条件　[reference](../2026-12-15-redline/outputs/frames/04-courier.png)

**图像输入原文**

    Photograph. A rare candid 35mm production still from an original live action Hong Kong thriller. Soft late afternoon sunlight in an old family racing garage. Candid close up of a weatherbeaten 53 year old Chinese male endurance racer, salt and pepper moustache, tired kind eyes under a scuffed ivory open-face helmet with two bright red longitudinal stripes, thick earpads and a small intercom microphone, navy blue firesuit, red shoulder harness with visor up, laughing with his adult daughter, a 31-year-old East Asian woman, slim oval face, short chin-length straight jet black bob with bangs, a single thin silver hoop earring and crimson leather racing jacket, ivory shirt. She is facing him and we see her from behind, cropped over her shoulder. He is about to give her a fist bump. Rust red machinery, cream walls, a fleeting moment of joy. Unretouched photographic textures, natural contrast, slight film grain. All the important details in the middle horizontal band. Widescreen. No overlays or typography.

**动态输入原文**

    The father smiles and knocks fists softly once with his daughter before she drops her hand. He laughs, his eyes crinkling with joy. Warm handheld home movie, tiny lens flare. One continuous live-action shot in real time, natural shutter blur, no cuts, no transitions, no title or captions. Authentic location audio.

<a id="src83"></a>

## 83　kitchen　[镜 139](storyboard.md#shot139)

[入剪文件](../2026-12-15-blackbox/outputs/optics/kitchen.mp4) · [上游文件](../2026-12-15-blackbox/outputs/takes/table.mp4) · [第一张可查条件图](../2026-12-15-blackbox/outputs/frames/bowls.png)

MiniMaxAI/MiniMax-H3 · ref2va + local-postprocess · 视频种子 89154222 · derived-recorded

在 H3 三脚架底片上合成两股数值平流的三维高斯蒸汽。 原始生成提示词、首图提示词、模型和种子继承自 origin，不代表后期输出发起过新的模型请求。

[视频提示词](../2026-12-15-blackbox/prompts/table.txt) · [实际条件对应的首图提示词](../2026-12-15-blackbox/prompts/bowls-image.txt) · [首图生成回执](../2026-12-15-blackbox/logs/bowls-image.json) · [生成回执](../2026-12-15-blackbox/logs/table.json) · [后期溯源证据](../2026-12-15-blackbox/logs/kitchen-optics.json) · [后期溯源证据](../2026-12-15-blackbox/kitchen.py)

图像模型　MiniMaxAI/MiniMax-H3-Image · 种子 11240442

条件　[first-frame](../2026-12-15-blackbox/outputs/frames/bowls.png)

条件　[reference](../2026-12-15-blackbox/outputs/frames/bowls.png)

条件　[last-frame](../2026-12-15-blackbox/outputs/frames/bowls.png)

**图像输入原文**

    Photograph. A rare candid 35mm production still from an original live action Hong Kong thriller. At morning in a tiny old Hong Kong home kitchen with beautiful sun patches. Intimate still life of TWO white stoneware bowls of hot clear noodle soup with scallions and a pair of wooden chopsticks at each setting on a scratched dining table. Wisps of steam clearly visible against dark wood. On the empty chair behind the second bowl sits a scuffed ivory open-face racing helmet with two bright red stripes running over its crown. Quiet, warm, worn, lived in, nobody there. Unretouched photographic textures, natural contrast, slight film grain. All the important details in the middle horizontal band. Widescreen. No overlays or typography.

**动态输入原文**

    Still life. The locked-off camera is completely static for the entire shot. Home kitchen in the morning. Two identical full bowls of noodles remain on the wooden table in front of the empty chair and the ivory helmet with two red stripes. Imperceptibly thin translucent wisps of steam rise from each broth in sunlight. Everything else stays perfectly still and sharp. No camera motion, no cutting, no focus change.
