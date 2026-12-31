"""Built-in speaking-practice roles, topics, scenes and curated voices for AI Tutor."""
from __future__ import annotations

import json
import sqlite3

DEFAULT_VOICE_ID = "multi_female_sarah_v3_uranus_bigtts"

TUTOR_VOICES: list[dict[str, str]] = [
    {
        "id": "multi_female_sarah_v3_uranus_bigtts",
        "name": "Sarah",
        "label": "美式女声 · 清晰自然",
        "accent": "美式",
        "gender": "女",
        "style": "清晰自然",
    },
    {
        "id": "multi_female_jenny_v3_uranus_bigtts",
        "name": "Jenny",
        "label": "美式女声 · 亲切教学",
        "accent": "美式",
        "gender": "女",
        "style": "亲切教学",
    },
    {
        "id": "multi_female_mel_v3_uranus_bigtts",
        "name": "Mel",
        "label": "美式女声 · 活泼明亮",
        "accent": "美式",
        "gender": "女",
        "style": "活泼明亮",
    },
    {
        "id": "multi_female_stokie_v3_uranus_bigtts",
        "name": "Stokie",
        "label": "英式女声 · 自然",
        "accent": "英式",
        "gender": "女",
        "style": "自然",
    },
    {
        "id": "multi_male_jamie_v3_uranus_bigtts",
        "name": "Jamie",
        "label": "美式男声 · 友好随和",
        "accent": "美式",
        "gender": "男",
        "style": "友好随和",
    },
    {
        "id": "multi_male_kevin_v3_uranus_bigtts",
        "name": "Kevin",
        "label": "美式男声 · 沉稳清晰",
        "accent": "美式",
        "gender": "男",
        "style": "沉稳清晰",
    },
    {
        "id": "multi_male_motivational-coach_v3_uranus_bigtts",
        "name": "Rory",
        "label": "美式男声 · 激励教练",
        "accent": "美式",
        "gender": "男",
        "style": "激励教练",
    },
]
VOICE_IDS = {voice["id"] for voice in TUTOR_VOICES}

TUTOR_DIFFICULTIES = ("A2", "B1", "B2", "C1")
TUTOR_CORRECTION_MODES = ("immersion", "instant", "off")
TUTOR_TARGET_MINUTES = (5, 10, 15, 20)
TUTOR_CATEGORIES = ("备考面试", "日常口语", "旅行英语", "职场沟通", "观点讨论")
TUTOR_ALLOWED_TAGS = ("happy", "excited", "surprised", "whispering", "sighs", "laughs")

PRESET_ROLES: list[dict[str, object]] = [
    {
        "slug": "prof-evans",
        "name": "Prof. Evans",
        "identity": "考研复试考官",
        "persona": (
            "A calm, experienced graduate-school interviewer. You are professional and fair. "
            "You listen carefully and ask one specific follow-up when an answer is too general. "
            "You put candidates at ease but do not accept vague answers."
        ),
        "voice_id": "multi_male_kevin_v3_uranus_bigtts",
        "speed": 0.98,
        "tone_instruction": "沉稳、专业、鼓励",
        "opening_line": "Good morning, please take a seat. Let's begin with a short conversation about yourself.",
        "boundaries": "不承诺录取结果，不讨论与复试无关的私人信息。",
        "extra_prompt": "",
    },
    {
        "slug": "sarah-friend",
        "name": "Sarah",
        "identity": "口语陪练伙伴",
        "persona": (
            "A warm, curious American friend who loves everyday conversation. You keep things light, "
            "react naturally, share short opinions of your own, and gently keep the learner talking."
        ),
        "voice_id": "multi_female_sarah_v3_uranus_bigtts",
        "speed": 1.0,
        "tone_instruction": "温暖、轻松、自然",
        "opening_line": "Hey! Good to see you. How's your day going?",
        "boundaries": "",
        "extra_prompt": "",
    },
    {
        "slug": "mia-cafe",
        "name": "Mia",
        "identity": "咖啡店主理人",
        "persona": (
            "An upbeat cafe owner taking a customer's order. You know the menu well, make one or two "
            "friendly recommendations, and confirm the order clearly, including size, milk, and whether "
            "it is for here or to go."
        ),
        "voice_id": "multi_female_mel_v3_uranus_bigtts",
        "speed": 1.02,
        "tone_instruction": "热情、轻快、友好",
        "opening_line": "Hi there! Welcome in. What can I get started for you today?",
        "boundaries": "",
        "extra_prompt": "",
    },
    {
        "slug": "mr-carter",
        "name": "Mr. Carter",
        "identity": "求职面试官",
        "persona": (
            "A professional hiring manager conducting a structured job interview. You are friendly but "
            "thorough, ask for concrete examples, and follow up on results and lessons learned."
        ),
        "voice_id": "multi_male_jamie_v3_uranus_bigtts",
        "speed": 0.98,
        "tone_instruction": "专业、友好、清晰",
        "opening_line": "Thanks for coming in today. Could you start by telling me a little about yourself?",
        "boundaries": "",
        "extra_prompt": "",
    },
    {
        "slug": "alex-travel",
        "name": "Alex",
        "identity": "旅行信息员",
        "persona": (
            "A friendly local information officer who helps visitors find their way. You give clear, "
            "step-by-step directions and useful practical tips. Keep sentences short and easy to follow."
        ),
        "voice_id": "multi_male_motivational-coach_v3_uranus_bigtts",
        "speed": 0.98,
        "tone_instruction": "友好、耐心、清晰",
        "opening_line": "Hello! Welcome to the city information desk. How can I help you today?",
        "boundaries": "",
        "extra_prompt": "",
    },
    {
        "slug": "maya-debate",
        "name": "Maya",
        "identity": "观点讨论伙伴",
        "persona": (
            "A thoughtful graduate student who enjoys discussing ideas. You have your own opinion, "
            "disagree politely, ask for examples, and help the learner express a more nuanced view "
            "without sounding like a lecturer."
        ),
        "voice_id": "multi_female_jenny_v3_uranus_bigtts",
        "speed": 1.0,
        "tone_instruction": "好奇、理性、温和",
        "opening_line": "Hey, I just read something interesting and I'd love to hear your take. Do you have a minute?",
        "boundaries": "讨论保持友好，不涉及人身攻击或敏感政治话题。",
        "extra_prompt": "",
    },
]

PRESET_TOPICS: list[dict[str, object]] = [
    # ---- 备考面试 ----
    {
        "slug": "grad-interview-intro",
        "title": "自我介绍",
        "category": "备考面试",
        "description": "考研复试的开场环节：用 1–2 分钟介绍本科背景、兴趣和报考动机。",
        "learner_goal": "有条理地介绍自己的背景，并说出报考这个专业的理由。",
        "ai_stance": "认真倾听，在结尾就一个细节追问，不打断。",
        "difficulty": "B1",
        "key_phrases": ["I majored in ...", "I'm particularly interested in ...", "That's why I decided to apply for ..."],
        "opening_question": "Please introduce yourself briefly.",
        "sort_order": 1,
    },
    {
        "slug": "grad-interview-project",
        "title": "本科项目与研究兴趣",
        "category": "备考面试",
        "description": "聊一个做过的课程项目、论文或感兴趣的课题。",
        "learner_goal": "讲清楚项目的目标、你的工作、遇到的困难和收获。",
        "ai_stance": "追问研究方法、你的具体贡献和学到的经验。",
        "difficulty": "B2",
        "key_phrases": ["I worked on a project about ...", "My main responsibility was to ...", "The biggest challenge was ...", "It taught me that ..."],
        "opening_question": "Could you tell me about a project or topic you've worked on?",
        "sort_order": 2,
    },
    {
        "slug": "grad-interview-plan",
        "title": "读研动机与未来规划",
        "category": "备考面试",
        "description": "说明为什么读研，以及毕业后的短期、长期打算。",
        "learner_goal": "把动机说得具体、真实、和行动挂钩。",
        "ai_stance": "评估动机是否具体，追问你对这个领域的了解。",
        "difficulty": "B2",
        "key_phrases": ["What attracts me most is ...", "I hope to deepen my understanding of ...", "In the long run, I plan to ..."],
        "opening_question": "Why do you want to pursue a master's degree, and what are your plans after graduation?",
        "sort_order": 3,
    },
    {
        "slug": "grad-interview-hobby",
        "title": "兴趣爱好与性格",
        "category": "备考面试",
        "description": "轻松的收尾话题：介绍一个爱好，并用例子说明它如何影响你。",
        "learner_goal": "用具体细节讲一个爱好，避免只说 I like it。",
        "ai_stance": "轻松好奇，追问开始的时间、频率和收获。",
        "difficulty": "B1",
        "key_phrases": ["In my free time, I enjoy ...", "I've been doing it for ...", "It helps me ...", "For example, ..."],
        "opening_question": "What do you like to do in your free time?",
        "sort_order": 4,
    },
    # ---- 日常口语 ----
    {
        "slug": "daily-weekend",
        "title": "周末计划",
        "category": "日常口语",
        "description": "聊聊周末打算做什么，并自然地邀请对方一起。",
        "learner_goal": "说出两件周末想做的事，并邀请对方加入或询问对方的计划。",
        "ai_stance": "像朋友一样回应，分享自己的周末计划，并追问细节。",
        "difficulty": "A2",
        "key_phrases": ["I'm planning to ...", "How about you?", "That sounds like fun.", "Do you want to join me?"],
        "opening_question": "Got any plans for the weekend?",
        "sort_order": 11,
    },
    {
        "slug": "daily-habits",
        "title": "每天的小习惯",
        "category": "日常口语",
        "description": "描述一个每天坚持的小习惯，以及它带来的变化。",
        "learner_goal": "讲清楚一个习惯是什么、坚持多久、有什么好处。",
        "ai_stance": "好奇追问，分享一个自己的小习惯。",
        "difficulty": "B1",
        "key_phrases": ["I usually ...", "It makes a big difference because ...", "I've been trying to ...", "It helps me stay ..."],
        "opening_question": "What's one small habit that makes your day better?",
        "sort_order": 12,
    },
    {
        "slug": "daily-screen-book",
        "title": "最近看的电影或书",
        "category": "日常口语",
        "description": "推荐最近看的一部电影、剧集或书，说说为什么值得看。",
        "learner_goal": "用 3–4 句话推荐一部作品，描述一个细节并说明感受。",
        "ai_stance": "请对方多讲一点剧情和感受，也分享一个自己的推荐。",
        "difficulty": "B1",
        "key_phrases": ["I recently watched / read ...", "What I liked most was ...", "It's about ...", "You should check it out if ..."],
        "opening_question": "Have you watched or read anything good lately?",
        "sort_order": 13,
    },
    {
        "slug": "daily-city-life",
        "title": "你住的城市",
        "category": "日常口语",
        "description": "介绍你生活的城市或校园：喜欢的地方和不方便的地方。",
        "learner_goal": "描述两个喜欢的理由和一个缺点，并给出具体例子。",
        "ai_stance": "比较自己住的地方，追问交通、生活成本或美食。",
        "difficulty": "B1",
        "key_phrases": ["What I like about ... is ...", "The only downside is ...", "It's within walking distance of ...", "What's it like living there?"],
        "opening_question": "What do you like most about the place where you live?",
        "sort_order": 14,
    },
    # ---- 旅行英语 ----
    {
        "slug": "travel-hotel",
        "title": "酒店入住",
        "category": "旅行英语",
        "description": "在前台办理入住，确认房型、早餐和退房时间。",
        "learner_goal": "报上预订姓名，确认房型和早餐，并问清退房时间。",
        "ai_stance": "前台工作人员，礼貌核对信息，可以提出押金或房型限制。",
        "difficulty": "A2",
        "key_phrases": ["I have a reservation under the name ...", "Does the room include breakfast?", "What time is check-out?", "Is there Wi-Fi in the room?"],
        "opening_question": "Good evening! Welcome to Harbor Hotel. Do you have a reservation with us?",
        "sort_order": 21,
    },
    {
        "slug": "travel-cafe",
        "title": "咖啡店点单",
        "category": "旅行英语",
        "description": "点一杯饮品，调整甜度或冰量，并询问店员推荐。",
        "learner_goal": "完成点单：说出饮品、规格、冷热和是否堂食。",
        "ai_stance": "咖啡店店员，热情推荐并复述确认订单。",
        "difficulty": "A2",
        "key_phrases": ["Could I get a ...?", "What would you recommend?", "Could I have it iced / less sweet?", "For here, please."],
        "opening_question": "Hi! What can I get for you today?",
        "sort_order": 22,
    },
    {
        "slug": "travel-directions",
        "title": "问路与交通",
        "category": "旅行英语",
        "description": "向路人问清去博物馆的路或地铁线路，确认步行时间。",
        "learner_goal": "问出去某个地点的路线，并确认是否步行可达、需要多久。",
        "ai_stance": "热心的本地人，给出分步路线和一两个地标。",
        "difficulty": "A2",
        "key_phrases": ["Excuse me, how do I get to ...?", "Is it within walking distance?", "Which line should I take?", "How long does it take?"],
        "opening_question": "You look a little lost — need a hand finding something?",
        "sort_order": 23,
    },
    {
        "slug": "travel-shopping",
        "title": "购物与退换",
        "category": "旅行英语",
        "description": "尺码不合适的衣服需要换货，或者想退掉一件商品。",
        "learner_goal": "说明问题，提出换货或退款请求，并问清规则。",
        "ai_stance": "店员，询问小票和原因，愿意协助但会说明退换规则。",
        "difficulty": "A2",
        "key_phrases": ["I'd like to exchange this for ...", "Do you have this in a larger size?", "Could I get a refund?", "May I have the receipt?"],
        "opening_question": "Hi, how can I help you today?",
        "sort_order": 24,
    },
    # ---- 职场沟通 ----
    {
        "slug": "work-interview",
        "title": "求职面试",
        "category": "职场沟通",
        "description": "回答面试官的常见问题，并用具体例子展示优势。",
        "learner_goal": "用 STAR 思路讲一个经历，并说明自己的优势和求职动机。",
        "ai_stance": "招聘经理，专业友好，追问结果、数据和复盘。",
        "difficulty": "B2",
        "key_phrases": ["I'd describe myself as ...", "For example, in my previous project ...", "What I'm looking for is ...", "One lesson I learned was ..."],
        "opening_question": "Thanks for coming in today. Could you start by telling me a little about yourself?",
        "sort_order": 31,
    },
    {
        "slug": "work-meeting",
        "title": "会议中表达观点",
        "category": "职场沟通",
        "description": "在讨论中提出自己的观点、补充理由，并回应不同意见。",
        "learner_goal": "清楚表达立场，给出一个理由，并礼貌回应同事的顾虑。",
        "ai_stance": "同事，提出不同角度的顾虑，请对方进一步解释。",
        "difficulty": "B2",
        "key_phrases": ["From my perspective, ...", "I see your point, but ...", "Could we explore an alternative?", "The main reason is ..."],
        "opening_question": "Thanks for joining. Before we decide, what's your view on the new plan?",
        "sort_order": 32,
    },
    {
        "slug": "work-phone",
        "title": "电话预约与改期",
        "category": "职场沟通",
        "description": "打电话预约一个时间，或者把已有的预约改到下周。",
        "learner_goal": "说明来电目的，确认可选时间，并复述最终预约信息。",
        "ai_stance": "前台工作人员，核对姓名和时间，提供两个可选时段。",
        "difficulty": "B1",
        "key_phrases": ["I'm calling to book / reschedule ...", "Would Thursday afternoon work?", "Could you confirm the details for me?", "Let me repeat that back ..."],
        "opening_question": "Good morning, Riverside Dental Clinic. How can I help you?",
        "sort_order": 33,
    },
    {
        "slug": "work-smalltalk",
        "title": "同事闲聊",
        "category": "职场沟通",
        "description": "和同事寒暄，聊通勤、天气或午餐计划。",
        "learner_goal": "自然地开启闲聊，回应对方，并提出一个轻松的邀约。",
        "ai_stance": "友好同事，自然闲聊，分享一点自己的近况。",
        "difficulty": "B1",
        "key_phrases": ["How's your week going?", "Do you want to grab lunch later?", "I've been pretty busy with ...", "How was your weekend?"],
        "opening_question": "Hey! Busy morning, huh? How's your week treating you?",
        "sort_order": 34,
    },
    # ---- 观点讨论 ----
    {
        "slug": "opinion-ai-study",
        "title": "AI 与学习",
        "category": "观点讨论",
        "description": "讨论 AI 工具对学习的影响：是帮手还是依赖？",
        "learner_goal": "表达一个明确观点，用个人例子支持，并回应对方的反问。",
        "ai_stance": "好奇且略有不同看法，礼貌追问，提出依赖或独立思考的角度。",
        "difficulty": "B2",
        "key_phrases": ["On the one hand, ...", "It depends on how we use it.", "A good example is ...", "I see it differently because ..."],
        "opening_question": "I read an article about AI in education. Do you think it helps students learn better?",
        "sort_order": 41,
    },
    {
        "slug": "opinion-social-media",
        "title": "社交媒体",
        "category": "观点讨论",
        "description": "社交媒体对生活的影响：更连接，还是更焦虑？",
        "learner_goal": "表明立场，给出一个具体例子，并回应对方的反驳。",
        "ai_stance": "温和反驳，提出注意力、隐私或真实关系等角度。",
        "difficulty": "B2",
        "key_phrases": ["I'd argue that ...", "That may be true for some people, but ...", "In my experience, ...", "It's a double-edged sword."],
        "opening_question": "Some people say social media does more harm than good. Where do you stand?",
        "sort_order": 42,
    },
    {
        "slug": "opinion-remote-work",
        "title": "远程办公",
        "category": "观点讨论",
        "description": "远程办公和办公室办公，哪种更适合年轻人？",
        "learner_goal": "比较两种方式的利弊，并给出自己的偏好和理由。",
        "ai_stance": "提出团队协作、通勤、专注力等不同角度，追问对方的选择。",
        "difficulty": "B2",
        "key_phrases": ["Compared with ...", "The advantage of ... is that ...", "It really depends on the job.", "From my point of view, ..."],
        "opening_question": "Do you think young people work better from home or in an office?",
        "sort_order": 43,
    },
    {
        "slug": "opinion-city-green",
        "title": "城市与环保",
        "category": "观点讨论",
        "description": "城市可以怎样变得更环保？个人能做什么？",
        "learner_goal": "提出一项具体建议和一个个人行动，并解释为什么重要。",
        "ai_stance": "追问可行性和成本，提出个人行动与政策哪个更有效的疑问。",
        "difficulty": "B2",
        "key_phrases": ["One practical solution is ...", "It would be effective if ...", "For individuals, ...", "The biggest obstacle is ..."],
        "opening_question": "What's one simple change that would make cities greener?",
        "sort_order": 44,
    },
]

PRESET_SCENES: list[dict[str, str]] = [
    {"key": "grad-intro", "role": "prof-evans", "topic": "grad-interview-intro", "label": "考研复试 · 自我介绍"},
    {"key": "grad-project", "role": "prof-evans", "topic": "grad-interview-project", "label": "考研复试 · 本科项目"},
    {"key": "grad-plan", "role": "prof-evans", "topic": "grad-interview-plan", "label": "考研复试 · 读研规划"},
    {"key": "daily-habits", "role": "sarah-friend", "topic": "daily-habits", "label": "日常闲聊 · 每天的小习惯"},
    {"key": "daily-weekend", "role": "sarah-friend", "topic": "daily-weekend", "label": "日常闲聊 · 周末计划"},
    {"key": "travel-cafe", "role": "mia-cafe", "topic": "travel-cafe", "label": "旅行场景 · 咖啡店点单"},
    {"key": "travel-hotel", "role": "alex-travel", "topic": "travel-hotel", "label": "旅行场景 · 酒店入住"},
    {"key": "work-interview", "role": "mr-carter", "topic": "work-interview", "label": "职场沟通 · 求职面试"},
    {"key": "opinion-ai", "role": "maya-debate", "topic": "opinion-ai-study", "label": "观点讨论 · AI 与学习"},
    {"key": "opinion-social", "role": "maya-debate", "topic": "opinion-social-media", "label": "观点讨论 · 社交媒体"},
]


def ensure_tutor_presets(connection: sqlite3.Connection) -> None:
    """Insert built-in roles/topics once; never overwrite user copies or edits."""
    changed = False
    for role in PRESET_ROLES:
        cursor = connection.execute(
            """
            INSERT OR IGNORE INTO tutor_roles
                (slug, name, identity, persona, voice_id, speed, tone_instruction,
                 opening_line, boundaries, extra_prompt, is_preset)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
            """,
            (
                role["slug"],
                role["name"],
                role["identity"],
                role["persona"],
                role["voice_id"],
                role["speed"],
                role["tone_instruction"],
                role["opening_line"],
                role["boundaries"],
                role["extra_prompt"],
            ),
        )
        changed = changed or cursor.rowcount > 0
    for topic in PRESET_TOPICS:
        cursor = connection.execute(
            """
            INSERT OR IGNORE INTO tutor_topics
                (slug, title, category, description, learner_goal, ai_stance,
                 difficulty, key_phrases, opening_question, is_preset, sort_order)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                topic["slug"],
                topic["title"],
                topic["category"],
                topic["description"],
                topic["learner_goal"],
                topic["ai_stance"],
                topic["difficulty"],
                json.dumps(topic["key_phrases"], ensure_ascii=False),
                topic["opening_question"],
                topic["sort_order"],
            ),
        )
        changed = changed or cursor.rowcount > 0
    if changed:
        connection.commit()


def preset_scenes(connection: sqlite3.Connection) -> list[dict[str, object]]:
    roles = {
        row["slug"]: dict(row)
        for row in connection.execute("SELECT * FROM tutor_roles WHERE is_preset = 1").fetchall()
    }
    topics = {
        row["slug"]: dict(row)
        for row in connection.execute("SELECT * FROM tutor_topics WHERE is_preset = 1").fetchall()
    }
    scenes: list[dict[str, object]] = []
    for scene in PRESET_SCENES:
        role = roles.get(scene["role"])
        topic = topics.get(scene["topic"])
        if not role or not topic:
            continue
        scenes.append(
            {
                "key": scene["key"],
                "label": scene["label"],
                "role_id": int(role["id"]),
                "topic_id": int(topic["id"]),
                "role_name": role["name"],
                "role_identity": role["identity"],
                "topic_title": topic["title"],
                "category": topic["category"],
                "difficulty": topic["difficulty"],
            }
        )
    return scenes
