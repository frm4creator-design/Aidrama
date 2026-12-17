# LAYAR · Malaysia AI Drama Studio

本机短剧工作台，供编剧、主编和执行制片人共用。公开示例采用虚构故事与测试色卡。仓库不含真实剧本、视频、付费模型、字体、登录状态或授权素材。

## 先试一集

Python 3.11 或更新版本。在仓库根目录运行以下命令。

```sh
python3 director/desk.py
```

打开 [本机导演工作台](http://127.0.0.1:8770/)，点击右侧主编意见跳到镜头。选择「改这场戏」，调整对白、微表情、转场与对嘴时长。「提示词」生成静帧和原速视频时间线。「制片检查」按每批价格估算全季。示例只下载草稿。正式项目放在仓库外，复制 director/example.json 后编辑集数、场景、分镜和报价，再运行下列命令。

```sh
python3 director/desk.py /path/to/project.json
```

图片放在与 project.json 同级的 assets 目录。assets 数组每项可设 file 为简单英文图片文件名。三联图额外设 panel 为 0、1 或 2。浏览器导入的图片、视频预览存在此浏览器的 IndexedDB，项目只记录引用，换浏览器、端口或电脑要重新绑定。正式项目保存会归档上版到 versions。多窗口并发保存会拒绝覆盖。预演使用无声参考帧，视频素材在这里仅作缩略参考。搜索外部图片时只在点击链接后发送参考名称。无声预演和源片分开复核。

## 两个独立岗位

- [剧本主编](.agents/skills/drama-story-editor/SKILL.md) 按第 3 秒、第 10 秒和片尾盲读，找出疏离点和缺失证据。再对照角色动机、知识边界和伏笔，交付两种尾钩与一版可拍改稿。编辑意见写入项目 editor 数组，每条包含 at、title、body。确认已按新稿复审后才清除 editorStale。
- [执行制片人](.agents/skills/layar-producer/SKILL.md) 检查导演意图、台词、场景、变速时长、生成预算、音画和文件版本。脚本能指出缺口，观众判断需另做盲测。
- [连载改编](.agents/skills/novel-series/SKILL.md) 管世界状态和角色知识。[短剧剪辑](.agents/skills/short-drama-auto-editor/SKILL.md) 管素材、切点和分轨。另含 [ZenStory 技能库](短剧自动剪辑/skills)，保留[上游许可](短剧自动剪辑/skills/LICENSE)。

```sh
python3 director/editor.py director/example.json
python3 director/producer.py director/example.json
python3 director/producer.py /path/to/project.json --video /path/to/cut.mp4 --strict
```

默认完全离线。editor 导出盲读字段，producer 生成 Markdown 核对单。逐字检查动作描述，去掉演员看不见的剧透。只有明确同意发送文本并接受 Codex 用量后才给其中一条加 --ask-codex。editor 使用两个独立 Codex CLI 会话先盲读再核对，producer 只做一次制片建议。命令行写标准输出，不自动回写审稿结果。切勿把私人结果写进公开仓库。

成片检查需要 FFmpeg 和 FFprobe。--strict 遇到待核或需修订返回 2。片长、竖幅、帧率、峰值、定格、黑场和文件指纹可以程序复核。口型、表演、剧情、授权需独立复核。evidence 的 director、script、cast、performance、cost、mix、audience、signoff 分别存具体审核记录，verifiedHash 绑定最终文件 SHA-256。无生成批次的插镜须确认来源与时长后标 insertVerified。记录由制片人负责真实性，工具不认证签名。

## 成本与后期

jobs 按批次登记整数源片秒数、模式与报价。shots 的 start、end 是成片秒点，sync 只填现场对白在成片中的秒数。默认声画在对白区同步 1.10 倍、保音高，非对白动作保留原速。OS 与设备音后加。马来文字幕 Classic、无标点、无标签。使用有权使用的本机字体，未安装时预览回退系统字体。

全季测算将已扣 spent、独立额外在途 pending 和未计费集数乘当前集规划价相加，再加 reserve。done 代表已从剩余配比中移除的集数，避免同一笔重复计入。示例 quote 是可替换的整批估价。复用和本机模式仅将该批云端积分计零，其他成本另记。云端实价须重新询价和确认。当前导演工作台没有下单接口。

## 整季工作室与连接

另一个入口是 [MY-Studio](短剧自动剪辑/MY-Studio/使用说明.md)。安装 Pillow、FFmpeg 和 FFprobe，在全新检出副本下运行以下命令。demo_assets 仅用于测试，会写合成色卡、测试计划与校准片，不要对真实生产目录运行。

```sh
cd 短剧自动剪辑/MY-Studio
python3 -m pip install Pillow
python3 -B demo_assets.py
python3 -B studio.py
```

按启动输出打开本机页面，/producer 可走四道审批演练。两个工作台分别保存状态。交接时用导演工作台导出的计划逐项核对，整季工作室的手工交接另有 JSON 结构。审批不能跨项目继承。

| 入口 | 使用条件 |
|---|---|
| pipeline.py | 本机已登录 Codex CLI。模型可用性及配额随个人账号决定 |
| video_link.py | 自行在 Codex 中连接 Higgsfield，使用 codex_apps 下的工具。生成必须绑定当前报价与明确授权 |
| chatcut_link.py | 自己注册 chatcut、登录 [ChatCut Web](https://chatcut.io/web-plugin/chatgpt) 并备好官方上传助手。上传和编辑另需授权 |
| check_om.py 与 om24.py | 可选 [OpenMontage](https://github.com/OpenMontageInc/OpenMontage) 精度测试，指定其源码目录和新的测试目录。仅测试恒定 24 fps 和独立音轨 |
| director/h3_local.py | 可选 [h3.c](https://github.com/antirez/h3.c)。设置 LAYAR_H3、LAYAR_H3_WEIGHTS 后先运行 python3 director/h3_local.py director/example.json A。加 --render-test 才实际在本机推理，未内置权重，不会切换到云端 |

连接代码不传递登录权限。原始部署、第三方插件、费用和本机模型需另行验证。Mac 图文剧另用系统 say 与 zsh。详见 [研究与取舍](RESEARCH.md)。

## 自动验证

在全新副本运行 bash ci/check.sh。只验证合成样例、预算、提示词、盲读隔离和工作流，不需要生产账号。可选安装 Node、Playwright 和 Chromium，在 director 和 MY-Studio 两个目录分别运行 node test_ui.cjs。浏览器测试只访问本机。测试通过不代表作品已通过观众审片。

### 本机制片看板

运行 `python3 -B director/monitor.py --studio "/path/to/private/delivery"`，打开 http://127.0.0.1:8773/ 。省略 --studio 时只读取公开仓库的 GitHub Actions。服务只监听本机，不需要令牌。每 30 秒读取本地状态，公开 API 缓存 125 秒，连接失败时标出上次快照。视频和本机制作数据不会上传到 GitHub。结束时在运行服务的终端按 Ctrl+C。

本机交付文件夹可以包含 dashboard.json、EP01.mp4 和同名 JPG。dashboard.json 支持 title、updated（ISO 时间）、target、cap、orders（每项包括 cost、completed 和 count）、episodes（每项包括 id、name、duration、status、ready 和 note）、tasks（每项为名称、状态、说明的三元组）和 notes。预算统计按本剧订单，不能用共享账户余额差推算。

`python3 -B director/review_cut.py CUT.mp4 30 cuts.csv CUT.ms.srt --logic evidence.json` 检查媒体、切点、马来语字幕与知情范围。cuts.csv 至少需要 in、out、source 三列，单位秒。evidence.json 与剧本共用 shots 格式，见 drama-story-editor 技能。未标注的逻辑、表情、口型、方言、真实观众意愿和版权仍需另审。GitHub 的 push、pull_request 和手动检查只执行合成测试，不能在云端启动收费生成、访问私人原片或发布剧集。

[竖屏剧的分镜、逐帧扫描与定格检查](director/FRAME_REVIEW.md)
