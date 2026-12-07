# 页脚徽标来源

- `assets/bua-logo.png`：北京农学院官网「文化北农」的[校徽下载](https://www.bua.edu.cn/images/logo4.png)，[说明页](https://www.bua.edu.cn/whbn.htm)。从原图裁出圆形校徽，移除右侧字体与颜色说明，保留原色及透明度。
- `assets/college-logo.png`：北京农学院[植物科学技术学院官网](https://zkxy.bua.edu.cn/)的[页头标识](https://zkxy.bua.edu.cn/images/logo.png)。从原图裁出左侧白色院徽，部署时用深绿底以保证对比度。

两图于 2026-12-07 获取。应用本地提供图片，无运行时第三方请求，不 AI 重绘、不用周年标识替代校徽。

## 部署路径

- `assets/bua-logo.png` → `static/branding/bua-logo.png`
- `assets/college-logo.png` → `static/branding/college-logo.png`

`apply_bioinformatics_branding.py` 会校验 PNG 尺寸后复制；页脚只在 `COURSE_ONLY_SLUG=degree` 的学位+主站渲染。院徽为白色透明图，使用深绿 `#14532d` 容器承托。
