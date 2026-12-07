# 学位+主站生物信息学品牌与公共页脚补丁

这个目录是独立补丁。仓库主分支不含生产站的完整模板，因此不直接覆盖仓库已有的同名文件。线上操作须先对匹配的应用副本核对锚点并完成验证。

## 结论与边界

- 只改主站（`COURSE_ONLY_SLUG=degree`）的**展示层**：`学位+` → `生物信息学`，侧栏副标题 `193 内网服务器` → `生物信息中心`。
- `home.html` 的 `Items that need your attention` 与 `Follow the latest updates` 两板块可分别隐藏/展开；右侧按钮为紧凑文字按钮，展开时显示“隐藏”，折叠后显示“展开”。偏好写入浏览器 `localStorage`，刷新后保留；点击顶栏通知（`#attention`）会展开通知板块。
- `base.html`、`auth_base.html`、`login.html` 三个独立壳都接入公共页脚；`base.html` 覆盖主应用所有子页，登录/认证页由后两者覆盖。页脚在短页贴视口底、长页贴内容底，不做 fixed 覆盖；AI 定高页可向下滚到底。
- degree 三壳的 `app.css`/`app.js` URL 追加 `?v=eduflow-branding-3`（Jinja 仅 degree 生效），避免浏览器继续使用旧缓存；其他两站 URL 与标记保持原样。
- 页脚：北京农学院校徽、植物科学技术学院院徽、`生物信息中心`、`mailto:sen.wang@bua.edu.cn`；手机端换行，不横向溢出。
- 跨站 gate 固定为 `config.get('COURSE_ONLY_SLUG') == 'degree'`。`生信（研）`、`生信（本）`两站不显示页脚/折叠按钮，课程名与现有显示行为不变。
- 不编辑 `.env`、SQLite、`app.py`、nginx、systemd；不改任何凭据。院徽/校徽不重绘、不联网抓取。

## 固定资源路径（请部署到这里）

| 源文件（补丁内） | 目标路径（应用目录） | 规格 | 用途 |
| --- | --- | --- | --- |
| `assets/bua-logo.png` | `static/branding/bua-logo.png` | 358×358，绿色 | 北京农学院校徽 |
| `assets/college-logo.png` | `static/branding/college-logo.png` | 93×89，白色透明 | 植物科学技术学院院徽 |

`apply_bioinformatics_branding.py` 会校验 PNG 头与尺寸，然后复制到上述路径。院徽为白色透明图，页脚固定用深绿容器 `#14532d` 承托；校徽用白色容器。两图缺失或读取失败时显示文字回退，不生成替代徽标。

来源说明保留在 `BRAND_ASSETS.md`：校徽来自北京农学院官网「文化北农」校徽下载，院徽来自植物科学技术学院官网页头标识，均为 2026-12-07 获取，仅本地提供。

> 名称口径：用户所说“植物科学计算学院”按同音/笔误处理，页面使用学院官网正式名“植物科学技术学院”；单位名严格保留用户要求的“生物信息中心”。

## 文件清单

| 文件 | 作用 |
| --- | --- |
| `apply_bioinformatics_branding.py` | 主 patcher；默认 dry-run，`--apply` 写入，`--check` 只校验，`--revert` 回退 |
| `brand_config.py` | 主会话已放入的配置层补丁：仅 degree 覆盖 `COURSE_NAME`/`COURSE_SUBTITLE`，供 `ensure_database` 的 `apply_course_branding` 同步本站课程行 |
| `templates/_bio_branding.html` | 显示别名宏；作为兼容层，配置层已改名时自然幂等 |
| `templates/_site_footer.html` | 公共页脚局部模板 |
| `branding.css` | 页脚、折叠按钮、手机断点样式（patcher 追加到 `static/app.css`） |
| `branding.js` | 折叠偏好、`#attention` 展开、页脚徽标 404 文字回退（patcher 插入到 `static/app.js`） |
| `assets/*.png` | 固定徽标输入，不修改 |
| `tests/` | 纯 Python/Jinja 单测；Flask 三站测试由主会话执行 |

## 接入锚点（patcher 只认这些精确片段）

| 文件 | 锚点/改动 |
| --- | --- |
| `templates/base.html` | `<!doctype html>` 后插入宏 import；课程切换 `<option>` 的 `{{ course.name }}` → `{{ course_name(course) }}`；侧栏 `{{ current_course.name }}`/`{{ current_course.subtitle }}` → 宏；`  </main>` 前插入 degree-gated footer include |
| `templates/home.html` | 两个 `panel-heading` 内插入 degree-gated `button[data-collapse-toggle]`；`.attention-list` 与 `.timeline` 加 `id` + `data-collapse-body` |
| `templates/auth_base.html` | `<!doctype html>` 后 import；标题 `{{ config.COURSE_NAME }}` → `{{ instance_course_name() }}`；`</main>` 后 footer |
| `templates/login.html` | 同上，另将 `登录{{ config.COURSE_NAME }}` → `登录{{ instance_course_name() }}` |
| `static/app.css` | 末尾追加 `branding.css`，带 `bioinformatics branding v3` 标记 |
| `static/app.js` | 在 `function escapeHtml` 前插入 `branding.js`，带同一版本标记 |

所有改动都有唯一锚点；第二次运行会报告 `already patched`，不会重复插入。锚点不匹配、半补丁或同名 footer 已存在时会拒绝而不是猜着改。

## 版本边界（fail-closed）

- patcher 只接受**原始未打补丁**的六个文件，或它自己写出的 v3。若检测到 `?v=eduflow-branding-2`、v2 CSS/JS marker 或 v2 箭头按钮，会直接报错退出；它不会删除 v2 marker 之后可能存在的未知内容，也不会猜测 v2 块的结束位置。
- 因此，已经装过 v2 的 app 必须先在 staging/备份中恢复原始 `templates/base.html`、`templates/home.html`、`templates/auth_base.html`、`templates/login.html`、`static/app.css`、`static/app.js`，再运行 v3 patch。原始文件可取自 v2 安装时生成的 `*.bioinfo-branding.bak.*`、Git 历史或发布包。
- 公共补丁推 Git 时保持同一约束；线上部署的 hash gate 不能替代 patcher 自身的 fail-closed 检查。

## 部署顺序（由主会话/运维执行）

1. 从**原始版本**的 app 副本（不是已装 v2 的目录）先 dry-run，核对 diff：

   ```bash
   cd /path/to/patches/bioinformatics_branding
   python3 apply_bioinformatics_branding.py --app-dir /path/to/eduflow/app
   ```

2. 配置层改名（主会话已有脚本；仅 degree 站执行，先核对 `config.py` SHA）：

   ```bash
   python3 brand_config.py /path/to/eduflow/app/config.py
   python3 brand_config.py /path/to/eduflow/app/config.py --apply
   ```

   该脚本只在 `COURSE_ONLY_SLUG == "degree"` 时覆盖 `COURSE_NAME=生物信息学`、`COURSE_SUBTITLE=生物信息中心`；`ensure_database()` 每请求已有的 `apply_course_branding()` 会把本站 `courses` 行同步为新值。因此不需要改 `.env`，也不会影响另外两站。

3. 对**原始副本**应用模板/CSS/JS/页脚补丁：

   ```bash
   python3 apply_bioinformatics_branding.py --app-dir /path/to/staging-original/app --apply
   ```

   若三站共用同一份应用代码，补丁只改这一份即可；Jinja gate 保证只有 degree 站渲染页脚/折叠/改名。若三站各自独立 app 目录，只对 degree 目录执行；对另外两站执行也不会显示新页脚，但没必要。不要把已装 v2 的目录直接交给 patcher；patcher 会拒绝。

4. HUP/重启 degree 站，按下方验收。

## 建议验证（GPT 执行）

```bash
# 1) 纯 Python/Jinja 单测（不依赖 Flask 登录）
python3 -m unittest discover -s patches/bioinformatics_branding/tests -v

# 2) patcher 语法与静态检查
python3 -m py_compile \
  patches/bioinformatics_branding/apply_bioinformatics_branding.py \
  patches/bioinformatics_branding/brand_config.py
node --check /path/to/eduflow/app/static/app.js

# 3) 对 staging 副本只校验
python3 patches/bioinformatics_branding/apply_bioinformatics_branding.py \
  --app-dir /tmp/eduflow-branding-stage/app --check
```

Flask 三站验收（主会话已有脚本，建议至少覆盖）：

- degree 主页：侧栏 `<strong>生物信息学</strong>`、`<small>生物信息中心</small>`；页面 `<title>` 不含“学位+”；登录/认证页标题为“生物信息学”。
- degree 主页：两个板块标题右侧各有紧凑文字按钮；展开时按钮显示“隐藏”，点击后内容隐藏且按钮显示“展开”、`aria-expanded=false`；刷新后保持；两个板块互不影响；点击顶栏通知跳到 `#attention` 时通知板块展开。键盘 Tab 到按钮时焦点环清晰可见。
- degree 所有继承 `base.html` 的子页 + 登录/认证页：底部有 footer；`GET /static/branding/bua-logo.png`、`/static/branding/college-logo.png` 均 200；footer 含 `生物信息中心` 和 `mailto:sen.wang@bua.edu.cn`。
- 手机宽度（≤580px）：footer 纵向排列，徽标 56×56，邮箱可换行，页面无横向滚动。
- 生信（研）/生信（本）：侧栏课程名仍为各自值，无 footer、无折叠按钮；登录/认证页标题仍为各自课程名。
- 版本边界：对已装 v2 的副本运行 `--apply` 必须返回 2 且不写任何文件；patcher 不得自动改写 v2 marker 之后的内容。
- 可选：`brand_config.py` 应用后，API `/api/auth/me` 的 `course.name` 也随 DB 同步为“生物信息学”；未应用时该 JSON 仍可能是旧值，但页面展示由模板宏兼容。

## 回退

```bash
python3 apply_bioinformatics_branding.py \
  --app-dir /path/to/eduflow/app --revert --backup-stamp <stamp>
```

`--apply` 输出会给出 backup stamp；每个被改文件旁有 `*.bioinfo-branding.bak.<stamp>`。回退只恢复本补丁的备份，不碰其他改动。配置层回退需恢复 `config.py` 备份并 HUP；数据库行会在下次 `apply_course_branding()` 时按配置重新同步。

## 已知边界

- 本补丁不修改 `app.py`；若配置层未应用，页面文字由 `_bio_branding.html` 宏在 degree gate 下兼容映射，API JSON 不在此补丁范围。
- 页脚只在 degree 站渲染；其他两站保持原样。
- 无 JavaScript 时折叠按钮不生效、板块默认展开；徽标文件存在时仍正常显示。
- 徽标必须用上面两个固定文件名；不要改名为其他名称而不改模板。院徽不要放在白底上，否则白色图形不可见。
