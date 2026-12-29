"""生成演示数据：分类、标签、图书与章节、读者、模拟阅读行为。

用法：
    python manage.py seed_demo --reset
"""
import random
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Avg, Count
from django.utils import timezone

from behavior.models import Favorite, Rating, ReadingEvent, ReadingSession
from library.models import Book, BookChapter, Category, Tag
from recommend.models import RecommendationLog

CATALOG = {
    "文学": [
        ("活着", "余华", ["现实", "人性", "时代"], "以福贵一生的沉浮写尽苦难中的坚韧"),
        ("平凡的世界", "路遥", ["现实", "乡土", "成长"], "在时代洪流中写普通人的奋斗与尊严"),
        ("围城", "钱钟书", ["经典", "爱情", "现实"], "用机智的笔调写出婚姻与人生的围城"),
        ("百年孤独", "加西亚·马尔克斯", ["经典", "魔幻", "家族"], "布恩迪亚家族七代人的百年兴衰"),
        ("红楼梦", "曹雪芹", ["经典", "爱情", "家族"], "以贾府兴衰写尽人间悲欢与世态炎凉"),
        ("骆驼祥子", "老舍", ["现实", "人性", "底层"], "一个车夫在城市里的挣扎与沉沦"),
        ("呐喊", "鲁迅", ["经典", "现实", "国民性"], "以短篇小说剖开旧中国的精神症候"),
        ("边城", "沈从文", ["乡土", "爱情", "经典"], "湘西小城里的纯真爱情与命运"),
        ("白鹿原", "陈忠实", ["乡土", "家族", "时代"], "关中平原上两大家族的百年变迁"),
        ("我与地坛", "史铁生", ["散文", "生命", "成长"], "在园中思考生命、苦难与母爱"),
    ],
    "历史": [
        ("史记", "司马迁", ["经典", "通史", "人物"], "纪传体通史记述上古至汉初的历史"),
        ("资治通鉴", "司马光", ["编年史", "政治", "通史"], "以编年体呈现战国至五代的政治兴衰"),
        ("万历十五年", "黄仁宇", ["明代", "制度", "人物"], "从一年切入剖析明代政治与制度困境"),
        ("明朝那些事儿", "当年明月", ["明代", "通俗", "人物"], "用通俗笔法讲述明朝三百年历史"),
        ("全球通史", "斯塔夫里阿诺斯", ["世界史", "通史", "文明"], "以全球视野梳理人类文明的发展脉络"),
        ("人类简史", "尤瓦尔·赫拉利", ["世界史", "文明", "人类学"], "从认知革命到科技革命重述人类历程"),
        ("中国通史", "吕思勉", ["通史", "中国史", "制度"], "系统梳理中国历史脉络的经典通史"),
        ("近代中国的新陈代谢", "陈旭麓", ["近代史", "社会", "变革"], "以新陈代谢为线索解读近代中国社会变迁"),
        ("丝绸之路", "彼得·弗兰科潘", ["世界史", "贸易", "文明"], "以丝绸之路重述世界历史的连接"),
        ("枪炮、病菌与钢铁", "贾雷德·戴蒙德", ["世界史", "地理", "文明"], "从地理与生态解释文明发展的差异"),
    ],
    "哲学": [
        ("论语", "孔子及弟子", ["儒家", "经典", "修身"], "记录孔子言行的儒家经典"),
        ("道德经", "老子", ["道家", "经典", "自然"], "以五千言阐释自然与处世的智慧"),
        ("庄子", "庄周", ["道家", "经典", "自由"], "以寓言与想象展开对逍遥的思考"),
        ("理想国", "柏拉图", ["西方哲学", "政治", "正义"], "以对话探讨正义、城邦与教育"),
        ("沉思录", "马可·奥勒留", ["斯多葛", "人生", "修心"], "罗马皇帝写给自己的哲学札记"),
        ("西方哲学史", "罗素", ["西方哲学", "通史", "思想"], "以清晰笔触梳理西方哲学的发展"),
        ("中国哲学简史", "冯友兰", ["中国哲学", "通史", "思想"], "面向大众的中国哲学史导读"),
        ("存在与时间", "海德格尔", ["现象学", "存在", "西方哲学"], "追问存在意义的现象学巨著"),
        ("纯粹理性批判", "康德", ["认识论", "西方哲学", "理性"], "奠定近代认识论的批判哲学"),
        ("悲剧的诞生", "尼采", ["美学", "西方哲学", "艺术"], "以日神与酒神精神解释悲剧"),
    ],
    "心理": [
        ("心理学与生活", "理查德·格里格", ["心理学", "通识", "认知"], "贴近生活的心理学入门教材"),
        ("社会心理学", "戴维·迈尔斯", ["社会学", "群体", "人际"], "系统讲解社会情境中的心理规律"),
        ("乌合之众", "古斯塔夫·勒庞", ["群体", "社会学", "心理"], "分析群体心理与从众现象"),
        ("思考，快与慢", "丹尼尔·卡尼曼", ["认知", "决策", "心理"], "揭示直觉与理性两套思维系统"),
        ("影响力", "罗伯特·西奥迪尼", ["说服", "社会心理", "行为"], "解析日常说服中的六大心理原则"),
        ("自卑与超越", "阿尔弗雷德·阿德勒", ["成长", "人格", "心理"], "从个体心理学谈自卑与自我超越"),
        ("爱的艺术", "埃里希·弗洛姆", ["关系", "人格", "心理"], "把爱作为一种需要学习的能力"),
        ("情绪心理学", "孟昭兰", ["情绪", "认知", "心理"], "系统介绍情绪的产生与调节机制"),
        ("认知心理学", "斯滕伯格", ["认知", "记忆", "思维"], "讲解注意、记忆与问题解决"),
        ("蛤蟆先生去看心理医生", "罗伯特·戴博德", ["咨询", "疗愈", "成长"], "用童话形式呈现一次心理咨询历程"),
    ],
    "社会": [
        ("乡土中国", "费孝通", ["社会学", "乡土", "中国"], "以差序格局等概念解读中国乡土社会"),
        ("社会学的想象力", "C. 赖特·米尔斯", ["社会学", "方法", "思想"], "连接个人经历与历史结构的社会学视角"),
        ("街角社会", "威廉·富特·怀特", ["田野", "社区", "社会学"], "一部经典的社区参与观察研究"),
        ("新教伦理与资本主义精神", "马克斯·韦伯", ["社会学", "宗教", "现代性"], "探讨宗教伦理与资本主义兴起的关系"),
        ("女性主义", "李银河", ["性别", "社会学", "理论"], "介绍女性主义的基本概念与流派"),
        ("娱乐至死", "尼尔·波兹曼", ["媒介", "文化", "社会"], "反思媒介形态对公共生活的影响"),
        ("江村经济", "费孝通", ["田野", "乡村", "经济"], "以开弦弓村为样本调查乡村社会"),
        ("小城镇四记", "费孝通", ["城镇化", "乡村", "社会"], "关注小城镇发展与社会转型"),
        ("社会契约论", "让-雅克·卢梭", ["政治", "哲学", "社会"], "论证主权在民的社会契约思想"),
        ("论自由", "约翰·密尔", ["自由主义", "政治", "社会"], "讨论个人自由与社会权力的边界"),
    ],
    "科技": [
        ("时间简史", "史蒂芬·霍金", ["宇宙", "物理", "科普"], "通俗讲述宇宙的起源与演化"),
        ("物种起源", "达尔文", ["生物", "进化", "科普"], "阐明自然选择与生物演化理论"),
        ("三体", "刘慈欣", ["科幻", "宇宙", "小说"], "以硬核设定展开宇宙文明图景"),
        ("自私的基因", "理查德·道金斯", ["生物", "进化", "科普"], "从基因视角解释生物行为"),
        ("宇宙的琴弦", "布赖恩·格林", ["物理", "宇宙", "科普"], "介绍弦理论与基本粒子"),
        ("数学之美", "吴军", ["数学", "信息", "科普"], "讲述数学在信息科学中的应用"),
        ("万物简史", "比尔·布莱森", ["科普", "科学史", "自然"], "以趣味笔法梳理科学发现史"),
        ("人工智能简史", "尼克", ["人工智能", "科学史", "科普"], "回顾人工智能的发展脉络"),
        ("寂静的春天", "蕾切尔·卡森", ["生态", "环境", "科普"], "揭示农药对生态系统的危害"),
        ("科学革命的结构", "托马斯·库恩", ["科学哲学", "科学史", "思想"], "提出范式转换与科学革命理论"),
    ],
    "计算机": [
        ("深入理解计算机系统", "兰德尔·布莱恩特", ["系统", "计算机", "基础"], "从程序员的视角理解计算机系统"),
        ("算法导论", "托马斯·科尔曼", ["算法", "数据结构", "计算机"], "系统讲解算法设计与分析"),
        ("代码大全", "史蒂夫·迈克康奈尔", ["软件工程", "编程", "实践"], "关于软件构建实践的经典著作"),
        ("人月神话", "弗雷德里克·布鲁克斯", ["软件工程", "管理", "项目"], "讨论软件开发中的人与组织问题"),
        ("计算机网络", "谢希仁", ["网络", "计算机", "教材"], "系统介绍计算机网络原理与协议"),
        ("数据库系统概论", "王珊", ["数据库", "计算机", "教材"], "讲解数据库原理、SQL 与系统实现"),
        ("Python编程：从入门到实践", "埃里克·马瑟斯", ["Python", "编程", "入门"], "以项目驱动的 Python 入门书"),
        ("流畅的Python", "卢西亚诺·拉马略", ["Python", "编程", "进阶"], "深入讲解 Python 的语言特性"),
        ("机器学习", "周志华", ["机器学习", "算法", "人工智能"], "系统梳理机器学习的经典方法"),
        ("推荐系统实践", "项亮", ["推荐系统", "算法", "实践"], "结合工程实践讲解推荐系统构建"),
        ("统计学习方法", "李航", ["机器学习", "统计", "算法"], "介绍统计学习的核心算法"),
        ("Django企业开发实战", "胡阳", ["Django", "Python", "Web"], "以企业项目讲解 Django 开发实践"),
    ],
    "经济": [
        ("国富论", "亚当·斯密", ["经济学", "经典", "市场"], "奠定古典经济学基础的分工与市场理论"),
        ("资本论", "卡尔·马克思", ["政治经济学", "经典", "资本主义"], "分析资本主义生产方式与价值规律"),
        ("经济学原理", "曼昆", ["经济学", "教材", "通识"], "以十大原理讲清经济学基础"),
        ("穷爸爸富爸爸", "罗伯特·清崎", ["理财", "财商", "投资"], "用两种金钱观谈资产与负债"),
        ("原则", "瑞·达利欧", ["管理", "投资", "成长"], "总结生活与工作中的原则体系"),
        ("战胜华尔街", "彼得·林奇", ["投资", "股票", "理财"], "分享选股与长期投资的经验"),
        ("管理的实践", "彼得·德鲁克", ["管理学", "组织", "实践"], "奠定现代管理学框架的经典"),
        ("创新者的窘境", "克莱顿·克里斯坦森", ["创新", "管理", "商业"], "解释颠覆式创新为何发生"),
        ("薛兆丰经济学讲义", "薛兆丰", ["经济学", "通识", "市场"], "用生活案例讲解经济学思维"),
        ("贫穷的本质", "阿比吉特·班纳吉", ["发展经济学", "贫困", "研究"], "基于实证研究讨论贫困的成因"),
    ],
    "艺术": [
        ("艺术的故事", "贡布里希", ["艺术史", "通识", "绘画"], "以清晰叙述串起西方艺术史"),
        ("美的历程", "李泽厚", ["美学", "艺术史", "中国"], "勾勒中国审美经验的历史脉络"),
        ("中国美术史", "洪再新", ["艺术史", "绘画", "中国"], "系统介绍中国美术的发展"),
        ("西方美术史", "房龙", ["艺术史", "绘画", "西方"], "以通俗方式讲述西方艺术"),
        ("设计中的设计", "原研哉", ["设计", "美学", "日本"], "探讨设计的本质与日常性"),
        ("写给大家看的设计书", "罗宾·威廉姆斯", ["设计", "排版", "入门"], "用四大原则讲清版式设计"),
        ("电影艺术：形式与风格", "大卫·波德维尔", ["电影", "艺术", "理论"], "系统讲解电影形式与叙事"),
        ("音乐欣赏", "埃伦·温纳", ["音乐", "艺术", "通识"], "引导读者进入音乐欣赏之门"),
        ("摄影构图艺术", "李强", ["摄影", "构图", "艺术"], "讲解摄影构图的基本方法"),
        ("艺术哲学", "丹纳", ["美学", "哲学", "艺术"], "从种族、环境、时代谈艺术发展"),
    ],
    "少儿": [
        ("小王子", "圣埃克苏佩里", ["童话", "成长", "经典"], "以星际旅行讲述爱与责任"),
        ("安徒生童话", "安徒生", ["童话", "经典", "少儿"], "收录丑小鸭等经典童话故事"),
        ("格林童话", "格林兄弟", ["童话", "经典", "少儿"], "民间故事整理而成的童话集"),
        ("夏洛的网", "E.B.怀特", ["童话", "友谊", "成长"], "一只蜘蛛用网守护友谊的故事"),
        ("窗边的小豆豆", "黑柳彻子", ["成长", "教育", "少儿"], "记录巴学园里自由的成长时光"),
        ("绿野仙踪", "弗兰克·鲍姆", ["冒险", "童话", "成长"], "桃乐丝与伙伴的奇妙旅程"),
        ("爱丽丝漫游奇境", "刘易斯·卡罗尔", ["幻想", "冒险", "童话"], "爱丽丝掉进兔子洞之后的幻想世界"),
        ("木偶奇遇记", "卡洛·科洛迪", ["童话", "成长", "冒险"], "木偶男孩学会诚实与勇气的故事"),
        ("海底两万里", "儒勒·凡尔纳", ["科幻", "冒险", "少儿"], "跟随鹦鹉螺号探索海底世界"),
        ("昆虫记", "法布尔", ["自然", "科普", "少儿"], "以观察笔记记录昆虫的生活"),
    ],
}

CATEGORY_DESC = {
    "文学": "小说、散文与经典文学作品",
    "历史": "中国史、世界史与历史人物",
    "哲学": "中西哲学经典与思想通史",
    "心理": "心理学通识、社会心理与自我成长",
    "社会": "社会学理论、田野调查与公共议题",
    "科技": "物理、生命科学与科学普及",
    "计算机": "编程、算法、数据库与人工智能",
    "经济": "经济学原理、投资理财与管理",
    "艺术": "美术、设计、电影与音乐",
    "少儿": "童话、成长与儿童科普",
}

CATEGORY_COLORS = list(range(10))


def make_chapters(book, category, tags, hook):
    t = book.title
    a = book.author
    tag_text = "、".join(tags[:2])
    common = (
        f"《{t}》是{a}的代表性作品之一，{hook}。本书属于{category}类，"
        f"围绕{tag_text}等主题展开，既适合作为相关主题的入门读物，也适合在有一定阅读积累后重新细读。"
    )
    chapters = [
        (
            "缘起：为什么读这本书",
            f"{common}\n\n"
            f"阅读一部作品，首先要知道它试图回答什么问题。{a}在《{t}》中把注意力放在{tag_text}这些看似熟悉、"
            "却容易被忽略的层面上，借助具体的材料、人物或论证，把这些主题重新摆到读者面前。\n\n"
            "建议阅读前先写下三个问题：这本书的核心议题是什么？作者用了怎样的叙述或论证方式？"
            f"书中的观点与自己的经验有哪些联系？带着问题进入{category}的世界，往往会读得更深、记得更久。",
        ),
        (
            "展开：内容脉络与关键主题",
            f"在《{t}》中，{a}围绕{tag_text}层层推进。作品先交代问题所处的背景，再通过若干具体的章节展开讨论，"
            "最后收束到对主题的回应。读者可以留意作者的论证节奏：哪些地方铺陈细节，哪些地方直接给出判断，"
            "哪些地方留白让读者自行体会。\n\n"
            f"就{category}类作品而言，理解本书的关键在于把握它与其他文本的对话关系："
            "它回应了什么问题，又为后来的讨论提供了哪些概念与材料。\n\n"
            "阅读时可以随手做批注，记录触动自己的句子、尚未理解的段落以及想要进一步查证的概念。"
            "这些批注会成为之后回顾本书时的重要线索。",
        ),
        (
            "余韵：读完之后的思考",
            f"读完全书，不妨回想最初写下的三个问题，看看自己的理解发生了哪些变化。"
            f"《{t}》留下的并不只是一个结论，更是一套观察{tag_text}的视角与方法。\n\n"
            f"如果希望继续深入，可以从两个方向延伸：一是寻找同一主题下{category}类的其他作品进行对照阅读；"
            "二是把书中的视角带回到自己的生活经验，看看它能解释哪些现象、又忽略了哪些问题。\n\n"
            "阅读的价值往往在合上书之后才慢慢显现。把这本书放到自己的书架上，过一段时间再读，"
            "也许会有新的发现。",
        ),
    ]
    return chapters


class Command(BaseCommand):
    help = "生成演示数据：分类、图书、章节、读者与模拟阅读行为"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="清空现有演示数据后重建")
        parser.add_argument("--readers", type=int, default=160, help="模拟读者数量")

    @transaction.atomic
    def handle(self, *args, **options):
        if options["reset"]:
            self._reset()
        if Book.objects.exists() and not options["reset"]:
            self.stdout.write(self.style.WARNING("已有数据，如需重建请加 --reset"))
            return
        random.seed(2026)
        now = timezone.now()
        rng = random.Random(2026)

        # 1) 分类
        categories = {}
        for i, name in enumerate(CATALOG.keys()):
            cat, _ = Category.objects.get_or_create(
                name=name, defaults={"slug": f"cat{i}", "description": CATEGORY_DESC.get(name, ""), "sort_order": i}
            )
            categories[name] = cat

        # 2) 标签与图书、章节
        books = []
        tag_cache = {}
        for name, items in CATALOG.items():
            for j, (title, author, tags, hook) in enumerate(items):
                bk = Book.objects.create(
                    title=title,
                    author=author,
                    publisher=["人民文学出版社", "商务印书馆", "清华大学出版社", "北京大学出版社", "译林出版社", "高等教育出版社"][j % 6],
                    publish_year=rng.randint(1995, 2024),
                    pages=rng.randint(180, 560),
                    category=categories[name],
                    description=(
                        f"{hook}。《{title}》是{author}的代表作之一，围绕{'、'.join(tags)}等主题展开，"
                        f"是{name}类中广受欢迎的读物。"
                    ),
                    source="seed",
                )
                for t in tags:
                    tag = tag_cache.get(t)
                    if tag is None:
                        tag, _ = Tag.objects.get_or_create(name=t, defaults={"slug": f"tag{len(tag_cache) + 1}"})
                        tag_cache[t] = tag
                    bk.tags.add(tag)
                for order, (title_ch, content) in enumerate(make_chapters(bk, name, tags, hook), start=1):
                    BookChapter.objects.create(book=bk, order=order, title=title_ch, content=content)
                books.append(bk)

        # 3) 用户
        User = get_user_model()
        admin, created = User.objects.get_or_create(
            username="admin",
            defaults={"is_staff": True, "is_superuser": True, "role": "admin", "nickname": "系统管理员"},
        )
        if created:
            admin.set_password("admin123456")
            admin.save()
        demo, created = User.objects.get_or_create(
            username="wangyong",
            defaults={"role": "reader", "nickname": "王勇"},
        )
        if created:
            demo.set_password("123456")
            demo.save()
            demo.preferred_categories.set([categories["计算机"], categories["文学"]])
        reader_names = ["陈晨", "李思", "周雨", "吴迪", "郑毅", "冯雪", "陈曦", "沈静", "韩梅", "杨帆", "朱琳", "何平", "高远", "林夕", "罗宾", "谢楠", "唐宁", "邓超", "曹阳", "苏晴"]
        readers = []
        n_readers = options["readers"]
        for i in range(n_readers):
            u = User(
                username=f"reader{i:03d}",
                role="reader",
                nickname=reader_names[i % len(reader_names)] + f"{i // len(reader_names) or ''}",
            )
            if i == 0:
                # reader000 作为“有行为数据的活跃读者”演示账号
                u.set_password("123456")
            else:
                u.set_unusable_password()
            u.save()
            readers.append(u)

        # 4) 模拟行为
        styles = ["deep"] * 40 + ["casual"] * 56 + ["browser"] * 40 + ["collector"] * 24
        rng.shuffle(styles)
        # 4 位用户完全没有行为（冷启动用户）；最后 5 本书不被任何用户交互（新书冷启动）
        sim_books = books[:-5]
        all_categories = list(categories.values())
        events = []
        ratings = []
        favorites = []
        sessions = []
        fav_pairs = set()
        rated_pairs = set()

        for idx, u in enumerate(readers):
            if idx >= n_readers - 4:
                continue  # 冷启动新读者
            style = styles[idx % len(styles)]
            pref_cats = rng.sample(list(CATALOG.keys()), rng.randint(1, 3))
            u.preferred_categories.set([categories[c] for c in pref_cats])
            pref_books = [b for b in sim_books if b.category.name in pref_cats]
            other_books = [b for b in sim_books if b.category.name not in pref_cats]

            n_sessions = {"deep": rng.randint(8, 16), "casual": rng.randint(3, 8),
                          "browser": rng.randint(5, 12), "collector": rng.randint(4, 10)}[style]
            start = now - timedelta(days=rng.randint(40, 60))
            for _ in range(n_sessions):
                if rng.random() < 0.15:
                    bk = rng.choice(other_books)
                else:
                    bk = rng.choice(pref_books)
                ts = start + timedelta(days=rng.randint(0, 59), hours=rng.randint(0, 23), minutes=rng.randint(0, 59))
                ts = min(ts, now - timedelta(minutes=5))
                events.append(ReadingEvent(user=u, book=bk, event_type="click", created_at=ts,
                                           meta={"src": rng.choice(["list", "rec", "search"])}))
                events.append(ReadingEvent(user=u, book=bk, event_type="view", created_at=ts + timedelta(seconds=3)))
                # 收藏
                if rng.random() < 0.22:
                    key = (u.id, bk.id)
                    if key not in fav_pairs:
                        fav_pairs.add(key)
                        favorites.append(Favorite(user=u, book=bk, created_at=ts + timedelta(minutes=1)))
                        events.append(ReadingEvent(user=u, book=bk, event_type="favorite", created_at=ts + timedelta(minutes=1)))
                # 评分（同一用户对同一本书只评一次）
                if rng.random() < 0.30:
                    key = (u.id, bk.id)
                    if key not in rated_pairs:
                        rated_pairs.add(key)
                        if bk.category.name in pref_cats:
                            score = rng.choices([5, 4, 3, 2], weights=[45, 35, 15, 5])[0]
                        else:
                            score = rng.choices([5, 4, 3, 2, 1], weights=[20, 30, 30, 15, 5])[0]
                        ratings.append(Rating(user=u, book=bk, score=score, created_at=ts + timedelta(minutes=2)))
                        events.append(ReadingEvent(user=u, book=bk, event_type="rate", created_at=ts + timedelta(minutes=2),
                                                   meta={"score": score}))
                # 阅读
                if style == "browser":
                    continue
                if style == "collector" and rng.random() < 0.5:
                    continue
                events.append(ReadingEvent(user=u, book=bk, event_type="read_start", created_at=ts + timedelta(minutes=4)))
                if style == "deep":
                    duration = rng.randint(25 * 60, 90 * 60)
                    final_progress = rng.randint(70, 100)
                elif style == "casual":
                    duration = rng.randint(5 * 60, 25 * 60)
                    final_progress = rng.randint(15, 60)
                else:  # collector
                    duration = rng.randint(3 * 60, 12 * 60)
                    final_progress = rng.randint(5, 35)
                finished = final_progress >= 95 or (style == "deep" and rng.random() < 0.35)
                if finished:
                    final_progress = 100
                # 分两段进度
                mid_progress = round(final_progress * rng.uniform(0.4, 0.7), 1)
                mid_dur = duration // 2
                events.append(ReadingEvent(user=u, book=bk, event_type="read_progress", duration_seconds=mid_dur,
                                           progress=mid_progress, created_at=ts + timedelta(minutes=10)))
                events.append(ReadingEvent(user=u, book=bk, event_type="read_progress", duration_seconds=duration - mid_dur,
                                           progress=final_progress, created_at=ts + timedelta(minutes=10) + timedelta(seconds=duration)))
                if finished:
                    events.append(ReadingEvent(user=u, book=bk, event_type="read_finish", progress=100,
                                               created_at=ts + timedelta(minutes=10) + timedelta(seconds=duration + 5)))
                sessions.append(ReadingSession(
                    user=u, book=bk, started_at=ts + timedelta(minutes=4),
                    last_active=ts + timedelta(minutes=10) + timedelta(seconds=duration),
                    duration_seconds=duration, progress=float(final_progress), finished=finished,
                ))
                # 跨类目浏览
                if rng.random() < 0.06:
                    other = rng.choice([b for b in sim_books if b.category_id != bk.category_id] or [bk])
                    events.append(ReadingEvent(user=u, book=other, event_type="category_jump", created_at=ts + timedelta(minutes=3),
                                               meta={"from": bk.category.name, "to": other.category.name}))

        ReadingEvent.objects.bulk_create(events, batch_size=2000)
        Rating.objects.bulk_create(ratings, batch_size=1000)
        Favorite.objects.bulk_create(favorites, batch_size=1000)
        ReadingSession.objects.bulk_create(sessions, batch_size=1000)

        # 5) 统计校正
        self._refresh_stats()

        self.stdout.write(self.style.SUCCESS(
            f"完成：分类 {Category.objects.count()} 个，图书 {Book.objects.count()} 本，"
            f"读者 {User.objects.filter(role='reader').count()} 名，事件 {ReadingEvent.objects.count()} 条，"
            f"评分 {Rating.objects.count()} 条，收藏 {Favorite.objects.count()} 条，会话 {ReadingSession.objects.count()} 条"
        ))
        self.stdout.write("管理员账号：admin / admin123456；演示读者：wangyong / 123456")

    def _reset(self):
        RecommendationLog.objects.all().delete()
        ReadingEvent.objects.all().delete()
        ReadingSession.objects.all().delete()
        Rating.objects.all().delete()
        Favorite.objects.all().delete()
        BookChapter.objects.all().delete()
        Book.objects.all().delete()
        Tag.objects.all().delete()
        get_user_model().objects.all().delete()
        Category.objects.all().delete()

    def _refresh_stats(self):
        ratings = {r["book_id"]: r for r in Rating.objects.values("book_id").annotate(avg=Avg("score"), cnt=Count("id"))}
        favs = {r["book_id"]: r["c"] for r in Favorite.objects.values("book_id").annotate(c=Count("id"))}
        views = {r["book_id"]: r["c"] for r in ReadingEvent.objects.filter(event_type="view").values("book_id").annotate(c=Count("id"))}
        clicks = {r["book_id"]: r["c"] for r in ReadingEvent.objects.filter(event_type="click").values("book_id").annotate(c=Count("id"))}
        finishes = {}
        for r in ReadingEvent.objects.filter(event_type="read_finish").values("book_id", "user_id").distinct():
            finishes[r["book_id"]] = finishes.get(r["book_id"], 0) + 1
        reads = {}
        for r in ReadingSession.objects.values("book_id", "user_id").distinct():
            reads[r["book_id"]] = reads.get(r["book_id"], 0) + 1
        for b in Book.objects.all():
            r = ratings.get(b.id)
            b.rating_avg = round(r["avg"], 2) if r else 0.0
            b.rating_count = r["cnt"] if r else 0
            b.favorite_count = favs.get(b.id, 0)
            b.view_count = views.get(b.id, 0)
            b.click_count = clicks.get(b.id, 0)
            b.read_count = reads.get(b.id, 0)
            b.finish_count = finishes.get(b.id, 0)
            b.save(update_fields=["rating_avg", "rating_count", "favorite_count", "view_count",
                                  "click_count", "read_count", "finish_count"])
