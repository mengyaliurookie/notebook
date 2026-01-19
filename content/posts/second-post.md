---
title: 第二篇：如何新增文章
date: 2026-01-18
summary: 在 content/posts 目录新增 Markdown 文件即可发布。
---

把新的 `*.md` 文件放到 `content/posts` 目录，并写上可选的元信息：

```text
---
title: 标题
date: 2026-01-01
slug: my-post
summary: 摘要
---

正文...
```

如果不写 `slug`，会默认使用文件名生成。然后刷新首页就能看到新文章。

