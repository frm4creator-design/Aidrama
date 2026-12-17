# 短剧制作技能选型

本轮在 GitHub 按短剧、剧本、分镜、视频生成、审片和剪辑等 20 组关键词检索。去重后 457 个候选，选读 36 个项目的说明或技能文档。检索有关键词和索引边界。入选阅读清单仅表示查阅过相关文档，不代表已经安装、获得商业授权或经过端到端验证。

## 采用的做法

| 阶段 | 参考 | 在工作台中的落点 |
|---|---|---|
| 剧本 | [动机](https://github.com/Vi7QY/screenwriter-skill)、[场景价值变化](https://github.com/jtydhr88/screenwriting-skills)、[开场冲突](https://github.com/oiuv/ai-short-drama/blob/main/skills/drama-script/SKILL.md) | 主编先盲读。每场让人物做一次要付代价的决定，删掉没有改变局面的解释 |
| 连续性 | [ZenStory](https://github.com/zenstory-ai/drama-skills)、[ArcReel](https://github.com/ArcReel/ArcReel) | 建人物、剧情日、参考编号、声源和道具台账，分开角色知道的事实与观众知道的事实 |
| 拍摄 | [机位和微动作](https://github.com/dapanng/new-skill/blob/main/seedance-storyboard-rules/SKILL.md)、[模型提示词](https://github.com/liyue-aigc/seedance-2-5-video-director) | 写明视线、手势、呼吸和说话顺序。按批次生成原速提示词，平台参数另行核对 |
| 质检 | [审稿](https://github.com/MartinKotac/microdrama-reviewer)、[短剧制作](https://github.com/suihe1/short-drama-production) | 区分能复述的因果与猜测。要求镜号、改法、预计新增素材和需人工复核处 |
| 精剪 | [OpenMontage](https://github.com/OpenMontageInc/OpenMontage)、[PySceneDetect](https://github.com/Breakthrough/PySceneDetect)、[WhisperX](https://github.com/m-bain/whisperX) | 以帧和有声区间检查剪辑。当前内置 FFmpeg 检测，后两项是后续可选工具，未自动转写 |
| 本地预演 | [LibTV](https://www.libtv.com/desktop)、[H3 本地运行指南](https://github.com/MiniMax-AI/awesome-minimax-h3-integration/blob/main/docs/run-h3-locally.md) | 素材绑定与提示词先在本机检查。引擎和权重另备，先测短片再作决定 |

## 低成本拍摄规则

开场先给一个有后果的动作，中段用可见物证接转折，结尾用同一个细节推翻刚建立的判断。用声音先入和视线动作接剪，避免每刀都铺音效。先让眼睛动，再让角色转头开口。只压缩对白段，已有变速时用目标速度除以原速度。留白让对手的反应成为下一个剧情节拍。

先合并同一场景和同一光位的生成段，再用道具、授权旧素材或本机合成做插镜。三段 8 秒源片和 7 秒插镜中，若原速对白合计 11 秒，变速后是 10 秒，总时长 30 秒。镜头关系、对手反应和最终情绪优先保留。插镜无来源时补列成本。价格取决于下单时的模型、时长、模式和报价。

## 已查阅项目

- [dapanng/new-skill](https://github.com/dapanng/new-skill/blob/main/seedance-storyboard-rules/SKILL.md)
- [zenstory-ai/drama-skills](https://github.com/zenstory-ai/drama-skills/blob/main/skills/short-drama/references/knowhow-index.md)
- [oiuv/ai-short-drama](https://github.com/oiuv/ai-short-drama/blob/main/skills/drama-script/SKILL.md)
- [0xsline/short-drama](https://github.com/0xsline/short-drama/blob/main/README.md)
- [eternityspring/shuohao-skills](https://github.com/eternityspring/shuohao-skills/blob/main/README.md)
- [xixihhhh/ai-short-drama-skill](https://github.com/xixihhhh/ai-short-drama-skill/blob/main/skills/dramake/SKILL.md)
- [YvonneMovingon/short-drama-skills](https://github.com/YvonneMovingon/short-drama-skills/blob/main/README.zh-CN.md)
- [UnderleveledBuilder/awesome-short-drama-skills](https://github.com/UnderleveledBuilder/awesome-short-drama-skills/blob/main/README.md)
- [Vi7QY/screenwriter-skill](https://github.com/Vi7QY/screenwriter-skill/blob/main/README.md)
- [A-cat-with-carrots/OnlyShot](https://github.com/A-cat-with-carrots/OnlyShot/blob/main/README.md)
- [liangdabiao/Seedance2-Storyboard-Generator](https://github.com/liangdabiao/Seedance2-Storyboard-Generator/blob/main/README.md)
- [zhaihao118/Micro-Drama-Skills](https://github.com/zhaihao118/Micro-Drama-Skills/blob/main/README.md)
- [021gink/short-drama-ai-skills](https://github.com/021gink/short-drama-ai-skills/blob/main/README.md)
- [suihe1/short-drama-production](https://github.com/suihe1/short-drama-production/blob/main/README.md)
- [iEdric/chinese-shortscript](https://github.com/iEdric/chinese-shortscript/blob/master/README.md)
- [Shanyin-ai/shanyin-director-master](https://github.com/Shanyin-ai/shanyin-director-master/blob/main/README.md)
- [Shanyin-ai/shanyin-screenwriting-master](https://github.com/Shanyin-ai/shanyin-screenwriting-master/blob/main/README.md)
- [62656456/ai-film-skills](https://github.com/62656456/ai-film-skills/blob/main/README.md)
- [jtydhr88/screenwriting-skills](https://github.com/jtydhr88/screenwriting-skills/blob/main/README.md)
- [moniankai/short-drama-script-standard](https://github.com/moniankai/short-drama-script-standard/blob/main/README.md)
- [MartinKotac/microdrama-reviewer](https://github.com/MartinKotac/microdrama-reviewer/blob/main/README.md)
- [jajmangold/microdrama-orchestrator](https://github.com/jajmangold/microdrama-orchestrator/blob/main/README.md)
- [Vincentwei1021/video-shotcraft](https://github.com/Vincentwei1021/video-shotcraft/blob/main/README.md)
- [AKCodez/higgsfield-claude-skills](https://github.com/AKCodez/higgsfield-claude-skills/blob/master/README.md)
- [machina-exm/film-studio-skills](https://github.com/machina-exm/film-studio-skills/blob/main/README.md)
- [mojomast/open-higgsfield-skills](https://github.com/mojomast/open-higgsfield-skills/blob/main/README.md)
- [beshuaxian/higgsfield-seedance2-jineng](https://github.com/beshuaxian/higgsfield-seedance2-jineng/blob/main/README.md)
- [ArcReel/ArcReel](https://github.com/ArcReel/ArcReel/blob/main/README.md)
- [liyue-aigc/seedance-2-5-video-director](https://github.com/liyue-aigc/seedance-2-5-video-director/blob/main/README.md)
- [kangarooking/director-skills](https://github.com/kangarooking/director-skills/blob/main/README.md)
- [shuyu-labs/BigBanana-AI-Director](https://github.com/shuyu-labs/BigBanana-AI-Director/blob/main/README.md)
- [Breakthrough/PySceneDetect](https://github.com/Breakthrough/PySceneDetect/blob/main/README.md)
- [carykh/jumpcutter](https://github.com/carykh/jumpcutter/blob/master/README.md)
- [OpenMontageInc/OpenMontage](https://github.com/OpenMontageInc/OpenMontage/blob/main/README.md)
- [Remotion-Dev/skills](https://github.com/remotion-dev/skills/blob/main/README.md)
- [m-bain/whisperX](https://github.com/m-bain/whisperX/blob/main/README.md)
