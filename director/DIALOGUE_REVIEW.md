# 对白、表演与场景颜色复核

## 角色的马来语与电话场景

一句话只交给一个角色。先列人物关系和此刻的企图，再写人物为了达到目的做的事。台词应当让听者有所反应。替换空泛解释时，保留称呼、时间、否定、钱数和证据来源。对同辈的 aku / kau、礼貌的 saya、家人间的 mak / abang 都要随关系选择。避免机械添加 lah。紧张时的吞咽、改口、突然收声要有动机。

例如，一方急着知道钱的去向，可以把冗长的解释收成 “Duit tu masuk akaun siapa”。如果对方答 “Nanti aku cek”，先让他把回单折回去，给怀疑留下空间。人物的猜测始终只归该人物。字幕可以把日期写成数字，录音仍按自然读法念出。

1. 逐句记录说话人、听者、具体时间和声源。现场发声要核对闭唇和起音，画内听者不要跟读。拍摄两边交谈时，让当前镜头所在空间的声音自然清晰。隔着手机听见的声音单独缩窄频带，先以 350 Hz 至 3.4 kHz 试听，再检查小扬声器上的清晰度。勿给所有女性角色套用相同变调。
2. 场内原声、设备、内心声、环境和配乐分轨。先听干声，后加薄底声接缝。注意尾字和转场音的先后。连集时只延展配乐和环境，保持原始对白时间。无意的叠字、房间底声中断、字幕早到、来电者和受话人拿错手机都要定位到秒。
3. 每条成片复核三次。关画面听写、静音核口型与道具、全屏看因果。回看手机听筒位置、屏幕朝向、左右手与每次接话。字幕不替代来电动作。对话中自然换气可能让嘴微张，逐字查看有没有跟读。技术检测仅能报告测得的信号。
4. 本地看板的「审片问题」绑定成片 SHA-256，标记只存浏览器。制片程序需要单独的复核记录。为计划提供 speechReview.sha256 和 speechReview.shots，按镜号记录 pronunciation、sync、source、handset 中适用的项目。每项需要 passed 为真并附带非空 note。换版后重新听审。看板勾选不会签发审查、收费或发布许可。

## 表演、声音和调色

[身体、面部和声线协同实验](https://pmc.ncbi.nlm.nih.gov/articles/PMC9117657/)提示可以同时观察几类细节。给演员安排动作顺序，如先避开目光、手指捏紧回单、回答时声音压低。把新动作放在角色获取信息之后。[语境与表情判断研究](https://pmc.ncbi.nlm.nih.gov/articles/PMC11299807/)提示相邻镜头会影响对中性表情的理解。先交代人物看到的东西，再剪回脸。

[悬念与配乐实验](https://www.nature.com/articles/s41599-022-01461-5)区分主观体验和生理反应。用短促声响提示物件，收低音乐让观众听清答案，回看时注意有没有盖掉呼吸或关键词。留存和付费效果需要实际盲测。

参考 [Rourke 示范](https://www.instagram.com/reel/Dfm67_EKQ1K/)的同素材分色比较法。项目自建 SDR LUT，分别处理医院 ward、温暖回忆 memory、当下 daylight、冲突 deception、冷调压力 pressure、创伤闪回 flash、手机屏幕 screen。色相权重只能减弱暖色中间调的偏色。先比较三处肤色和白色道具，再套用同场镜头。保持同一场景同一处理，不逐帧调整曝光。叠字幕前套色，转码后核对音频哈希和帧数。

```sh
python3 director/scene_grade.py daylight scene.cube --strength 0.85
ffmpeg -i input.mp4 -vf 'lut3d=file=scene.cube:interp=tetrahedral' -c:a copy look.mp4
```

## 参考项目

按截图名称核对公开的 README 或技能说明。多个同名项目仅列候选，WRITING.md 缺少仓库归属，未作归因。仅参考方法，不安装第三方脚本。中英文文风提示用于发现套话、保存语义和逐句试读。分类器无法验证马来语口音、表演和嘴型。界面设计、长文写作、风格研究各自只适用于对应环节。

### 逐句编辑、去套话和场景表达

- [hardikpandya/stop-slop](https://github.com/hardikpandya/stop-slop/blob/main/SKILL.md)
- [op7418/Humanizer-zh](https://github.com/op7418/Humanizer-zh/blob/main/SKILL.md)
- [blader/humanizer](https://github.com/blader/humanizer/blob/main/SKILL.md)
- [MrGeDiao/shuorenhua](https://github.com/MrGeDiao/shuorenhua/blob/main/README.md)
- [hylarucoder/ai-flavor-remover](https://github.com/hylarucoder/ai-flavor-remover/blob/main/README.md)
- [LifelongLazyLearner/qu-ai-wei](https://github.com/LifelongLazyLearner/qu-ai-wei/blob/main/SKILL.md)
- [OUBIGFA/De-AI-Prompt-Enhancer-Writer-Booster-SKILL](https://github.com/OUBIGFA/De-AI-Prompt-Enhancer-Writer-Booster-SKILL/blob/main/README.md)
- [adenaufal/anti-slop-writing](https://github.com/adenaufal/anti-slop-writing/blob/main/README.md)
- [lynote-ai/humanize-text](https://github.com/lynote-ai/humanize-text/blob/main/README.md)
- [baibanbao/qu-ai-wei](https://github.com/baibanbao/qu-ai-wei/blob/main/SKILL.md)
- [VincentOld/stop-slop-zh](https://github.com/VincentOld/stop-slop-zh/blob/main/SKILL.md)

### 风格、流程和长文

- [Leonxlnx/taste-skill](https://github.com/Leonxlnx/taste-skill/blob/main/README.md)
- [dongbeixiaohuo/writing-agent](https://github.com/dongbeixiaohuo/writing-agent/blob/main/README.md)
- [alchaincyf/nuwa-skill](https://github.com/alchaincyf/nuwa-skill/blob/main/SKILL.md)
- [stephenlzc/humanize-mba-text-skill](https://github.com/stephenlzc/humanize-mba-text-skill/blob/main/SKILL.md)

### 检测方法及其局限

- [Hello-SimpleAI/chatgpt-comparison-detection](https://github.com/Hello-SimpleAI/chatgpt-comparison-detection/blob/main/README.md)
- [promptslab/openai-detector](https://github.com/promptslab/openai-detector/blob/main/README.md)
- [YuchuanTian/AIGC_text_detector](https://github.com/YuchuanTian/AIGC_text_detector/blob/main/README.md)
