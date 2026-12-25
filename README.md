# Cut工具箱

> **开源软件 · 禁止贩卖 · 违法必究** —— 本项目以 MIT 协议开源，永久免费，禁止任何形式的付费倒卖或商业售卖，违者必究。

本地桌面工具箱，目前包含三个模块：

1. **字体管理** —— 管理剪映下载的字体与系统字体：自动刷新、实时预览、导出、安装、卸载
2. **美颜预设** —— 管理「人物名 - 美颜参数」预设：自动读取剪映「美颜预设」目录（BeautyFace），编辑保存同步写回剪映，导出 TXT 与 SOP 文档
3. **花字预设** —— 管理「账号名 + 字幕样式 + 花字样式」预设：新建 / 编辑 / 删除，从剪映文本预设（Text_V2 的 .textpreset）导入，导出与导入 JSON 文件

## 使用

**直接双击 `Cut工具箱.exe`**。程序会自动定位剪映数据目录，并弹出独立应用窗口；关闭窗口即自动退出。换电脑时把 exe 拷过去双击即可，目录会自动重新查找。

开发模式（需要 Python 3.9+ 和 `fonttools`）：

```
python app.py                  # 默认浏览器打开 http://127.0.0.1:8765/
python app.py --window         # 独立应用窗口
python app.py --port 9000      # 指定端口
python app.py --data "D:\...\JianyingPro\User Data"   # 手动指定数据目录
```

## 字体管理

- **自动查找剪映目录**：环境变量 `JIANYING_DATA_DIR` → 当前用户 `%LOCALAPPDATA%\JianyingPro\User Data` → 所有固定磁盘下的 `Users\*\AppData\Local\{JianyingPro,CapCut}\User Data` → 各磁盘根目录及 Program Files 下的剪映目录；顶部「切换目录」可查看候选并手动切换（记住选择）
- **字体来源**：剪映（`Cache\effect` 特效缓存、`Cache\AITextTemplate\Resource` AI 文字模板、`Resources\Font` 内置）、系统字体（只读）、用户安装字体（可卸载）
- **自动刷新**：每 4 秒检查一次，剪映里新下载的字体自动出现并提示
- **预览 / 搜索 / 筛选 / 排序 / 去重合并**，导出、安装到用户字体库、卸载用户字体

## 美颜预设

> 数据来源：剪映「美颜预设」保存在「预设保存位置」的 `BeautyFace\<预设名>\<预设名>.json`（路径记录在 `Config\globalSetting` 的 `customPresetPath`，默认也可在各磁盘的 `JianyingPro Presets` 目录找到）。每个 JSON 保存了该预设的全部参数值（0~1 归一化）。

- **从剪映导入预设**：自动定位剪映「美颜预设」目录，读取全部预设（预设名即人物名，如 张雨桐、翟鹏元、贾青）与完整参数，重复导入会更新参数；导入时自动清理旧版留下的无参数占位记录。找不到预设目录时回退读取旧版明文草稿
- **保存即同步回剪映**：在工具箱「编辑」里保存预设后会直接写回剪映 BeautyFace 目录——改名会重命名预设文件夹、json、png 并更新 config.json；改参数按「面板值÷100」写回 value（不在参数里的归 0，新增参数自动补 resource id）；新建预设会同步在剪映新建预设，删除预设会同步从剪映删除。写完后在剪映里重新打开「美颜预设」面板即可看到变化（剪映不会自动刷新界面，必要时重启剪映）
- **新建 / 编辑预设**：人物名、预设名、整体预设（粉红芭比、韩系清透、蜜桃初妆、冻龄幼态、自然柔光、轻氧真实、少年光感）+ 强度，以及 4 组滑杆参数（共 58 项，名称与取值范围来自剪映 12.0 美颜面板配置）：
  - 肤质：磨皮、美白、匀肤、丰盈、祛斑祛痘、祛法令纹、祛黑眼圈、亮眼、白牙、清晰
  - 脸型：流畅脸、小脸、瘦脸、窄脸、V脸、短脸、下颌线、下颌骨、颧骨、下巴长短、下庭、中庭、上庭、发际线
  - 五官：大眼、眼距、开眼角、眼高低、眼倾斜、鼻梁、鼻高低、鼻大小、立体鼻、小翘鼻、驼峰鼻、山根、嘴大小、嘴高低、嘴倾斜、微笑唇、笑容、眉高低、眉间距、眉峰、眉倾斜
  - 美体：小头、天鹅颈、瘦手臂、直角肩、宽肩、纤细、匀称、瘦身、瘦腰、瘦腿、长腿、丰胸、美胯
  - 备注：记录口红/腮红/眼影等美妆（剪映预设里的美妆/肤色信息导入后备注显示）
- **导出**：
  - `剪映美颜预设_时间.txt`：每个预设详细参数清单
  - `剪映美颜SOP_时间.txt`：SOP 文档（按人物名列出美颜参数 + 末尾「人物名-美颜参数」速查）
  - 可只导出所选或全部

预设数据保存在 `%LOCALAPPDATA%\JianyingFontManager\beauty_presets.json`（打包版）。

## 打包

```
pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "Cut工具箱" ^
  --add-data "static;static" --icon "static\app.ico" app.py
```

## 备注

- 字体来自剪映缓存与系统，部分为商业授权字体，仅供本机自用，请勿二次分发。
- 剪映清理缓存可能删除缓存字体，重要字体建议导出备份。

## 花字预设

模块文件：`textpreset.py`，数据保存在 `%LOCALAPPDATA%\JianyingFontManager\text_presets.json`。

- **预设字段**：账号名、预设名、类型（字幕样式 / 花字样式）、备注；一条预设同时带有两组样式：
  - **字幕样式**：字体、字号、粗体、斜体、下划线、颜色（纯色 / 渐变起止色 + 角度）、位置（X / Y，剪映归一化坐标）、描边（开关、颜色、粗细）、阴影（开关、颜色、不透明度、距离、角度、模糊）、发光（开关、颜色、强度、范围、水平 / 垂直角度）
  - **花字样式**：同上，另加 **备用字体**、**花字资源 ID**（flowerResId）
- **从剪映导入**：读取 `JianyingPro Presets\Text_V2\*.textpreset`（明文 JSON），把剪映 `style` 映射为上述字段（font_name→字体、font_size→字号、has_bold_width→粗体、italic_degree→斜体、has_underline→下划线、fill_color→颜色、border_→描边、shadow_→阴影、light_→发光、transform_x/y→位置、flowerResId→花字资源）；按文件路径去重更新
- **导出 / 导入 JSON**：导出 `剪映花字预设_时间.json`（`{"app":"jianying-toolbox","type":"text_presets","version":1,"presets":[...]}`），可通过「导入 JSON」原样导回（按 账号名+预设名 合并更新）

## 安装包

- 生成：`installer\Cut工具箱.iss`（Inno Setup 6，需简体中文语言文件 `installer\ChineseSimplified.isl`）
  ```
  iscc installer\Cut工具箱.iss   # ISCC.exe 位于 Inno Setup 安装目录
  ```
  产物：`dist\Cut工具箱_安装包_v3.0.0.exe`
- 中文安装向导：欢迎页列软件功能（字体管理 / 美颜预设 / 花字预设）；安装到 `%LOCALAPPDATA%\Programs\Cut工具箱`（无需管理员）；可选桌面快捷方式；安装完成页显示版权页（`installer\版权与开源声明.txt`：**7 Dots © 2026**、开源组件协议 Python/fontTools/PyInstaller/Inno Setup、剪映版权提示——第三方工具与剪映官方无关、仅读取本机数据、勿商用二次分发）

## 界面外观

- 左侧竖向导航栏：字体管理 / 美颜预设 / 花字预设，每个是竖排圆角矩形按钮（图标在上、文字在下）
- 侧边栏底部「外观」：浅色 / 深色主题切换；6 个预设主题色 + 自定义取色器（`input[type=color]`）
- 主题与主题色保存在浏览器 localStorage（`jy_theme` / `jy_accent`），下次打开保留；界面颜色通过 CSS 变量（`--accent` / `--accent-rgb` / `--accent-2` 等）统一驱动

## 备份 / 恢复

- 每个板块工具栏里都有「一键备份」：字体板块备份剪映来源字体（zip，约 225MB，含 manifest）；美颜预设 / 花字预设板块备份各自的预设数据（zip）
- 侧边栏「数据」区的「一键备份」= 全部备份（美颜预设 + 花字预设 + 字体合成一个 zip）
- 侧边栏「一键恢复」：上传任意备份文件（zip 或之前导出的花字预设 JSON），后端自动识别类型（花字预设 / 美颜预设 / 字体 / 全部）并恢复：
  - 美颜预设：合并到 beauty_presets.json，并尽力写回剪映 BeautyFace
  - 花字预设：合并到 text_presets.json
  - 字体：解压到导出目录的 `Cut工具箱_字体恢复_时间` 文件夹
- 接口：`POST /api/backup {kind: beauty|text|fonts|all, dest}`、`POST /api/restore`（multipart/form-data，字段名 `file`）
