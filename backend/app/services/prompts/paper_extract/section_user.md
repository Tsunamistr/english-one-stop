你在提取整卷格式包中的第 {{index}}/{{total}} 个 section。
试卷：{{year}} 年 · {{subject}} · {{paper_title}}
当前 section：{{section_title}}（kind={{kind}}，type={{type}}，subtype={{subtype}}），所在页码：{{pages}}
只提取当前 section 的内容；同一页上可能还有其它 section 的题目或说明，请忽略不属于本 section 的内容，不要重复上一节内容。

{{answer_rule}}

请严格输出下面结构的 JSON（不要 markdown 围栏、不要额外解释）：

{{schema}}

notes 可为空数组；除 notes 外不要添加解释性字段。
