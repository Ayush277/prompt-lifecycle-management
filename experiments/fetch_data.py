"""Download small, balanced samples of public datasets and save them as JSON in data/. Run once."""
import json
import random
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
API = "https://datasets-server.huggingface.co"
PER_TASK = 80  # 20 pilot inputs + 20 inputs for the gate + 40 held-out inputs for the reference measurement
SEED = 7

# task: (dataset, config, split, text column, label column, {stored label: name used in the prompt}, licence)
TASKS = {
    "support_topic": ("PolyAI/banking77", "default", "test", "text", "label",
                      {11: "card arrival", 41: "lost or stolen card", 32: "exchange rate", 59: "top up failed", 21: "change pin"}, "CC BY 4.0"),
    "ticket_routing": ("bitext/Bitext-customer-support-llm-chatbot-training-dataset", "default", "train", "instruction", "category",
                       {"ORDER": "order", "REFUND": "refund", "DELIVERY": "delivery", "ACCOUNT": "account", "INVOICE": "invoice"}, "CDLA-Sharing-1.0"),
    "news_topic": ("fancyzhx/ag_news", "default", "test", "text", "label",
                   {0: "world", 1: "sports", 2: "business", 3: "technology"}, "research use"),
    "review_sentiment": ("cornell-movie-review-data/rotten_tomatoes", "default", "test", "text", "label",
                         {0: "negative", 1: "positive"}, "research use"),
    "sms_filter": ("ucirvine/sms_spam", "plain_text", "train", "sms", "label", {0: "not spam", 1: "spam"}, "CC BY 4.0 (UCI)"),
    "assistant_intent": ("DeepPavlov/snips", "default", "test", "utterance", "label",
                         {0: "add to playlist", 1: "book restaurant", 2: "get weather", 3: "play music", 4: "rate book"}, "CC0 (SNIPS)"),
    "article_type": ("fancyzhx/dbpedia_14", "dbpedia_14", "test", "content", "label",
                     {0: "company", 3: "athlete", 8: "village", 9: "animal", 12: "film"}, "CC BY-SA 3.0"),
    "language_id": ("papluca/language-identification", "default", "test", "text", "labels",
                    {"en": "english", "fr": "french", "de": "german", "es": "spanish", "it": "italian"}, "research use"),
}


def get(path: str, **params) -> dict:
    url = f"{API}/{path}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={"User-Agent": "plm-research"})
    for attempt in range(8):
        try:
            with urllib.request.urlopen(request, timeout=12) as r:
                return json.load(r)
        except OSError:
            if attempt == 7:
                raise


def rows(dataset, config, split, offset=0, length=100) -> list[dict]:
    return [r["row"] for r in get("rows", dataset=dataset, config=config, split=split, offset=offset, length=length)["rows"]]


def labelled_rows(dataset, config, split, where, rng) -> list[dict]:
    """The first page of matching rows plus three random pages, so that the sample covers the whole split."""
    def page(offset):
        return get("filter", dataset=dataset, config=config, split=split, where=where, offset=offset, length=100)
    first = page(0)
    offsets = rng.sample(range(0, first["num_rows_total"], 100), min(3, -(-first["num_rows_total"] // 100)))
    return [r["row"] for reply in [first] + [page(o) for o in offsets if o] for r in reply["rows"]]


def fill(text: str, rng) -> str:
    """The support dataset contains slots such as {{Order Number}}. Give the numbers a value."""
    return re.sub(r"\{\{(Order|Invoice) Number\}\}", lambda _: str(rng.randint(10000, 99999)), text)


def clean(text: str) -> str:
    text = re.sub(r"&lt;.*?&gt;|<.*?>|\\+", " ", text).replace("#39;", "'").replace("&amp;", "&")
    return re.sub(r"\s+", " ", text).strip()


def sample_task(name: str) -> tuple[str, dict]:
    dataset, config, split, text, label, names, licence = TASKS[name]
    rng, cases, per_label = random.Random(f"{SEED}-{name}"), [], PER_TASK // len(names)
    def fetch(value):
        condition = f"\"{label}\"='{value}'" if isinstance(value, str) else f"\"{label}\"={value}"
        return labelled_rows(dataset, config, split, condition, random.Random(f"{SEED}-{name}-{value}"))
    with ThreadPoolExecutor(5) as pool:
        pages = list(pool.map(fetch, names))
    for title, page in zip(names.values(), pages):
        found = sorted({clean(fill(r[text], rng)) for r in page})
        usable = [t for t in found if 3 <= len(t.split()) <= 60 and "{{" not in t]
        if len(usable) < per_label:
            raise ValueError(f"{name}/{title}: only {len(usable)} usable rows")
        cases += [{"input": t, "expected": title} for t in rng.sample(usable, per_label)]
    rng.shuffle(cases)
    return name, {"source": dataset, "licence": licence, "labels": list(names.values()), "cases": cases}


def synthetic() -> dict:
    """Two extraction tasks with exact answers, generated from sentence templates."""
    rng = random.Random(SEED)
    openers = ["Hi, ", "Hello team, ", "", "Good morning. ", "Quick question: "]
    orders = ["my order {} has not arrived yet.", "can you cancel order {} please?", "I was charged twice for order {}.",
              "order {} came with a broken lid.", "where is my parcel? The order number is {}.", "please change the address on order {}."]
    extras = ["", " I paid by card on Monday.", " My phone number is 98{:08d}.", " I ordered 3 items.", " Thanks!"]
    order_cases = []
    for _ in range(PER_TASK):
        number = str(rng.randint(10000, 99999))
        extra = rng.choice(extras).format(rng.randint(0, 99999999))
        order_cases.append({"input": rng.choice(openers) + rng.choice(orders).format(number) + extra, "expected": number})
    months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
    events = ["The meeting is on {}.", "Submit the form before {}.", "Her flight lands on {} at 6 pm.", "The warranty ends on {}.",
              "We signed the contract on {}.", "The exam has moved to {}."]
    date_cases = []
    for _ in range(PER_TASK):
        d, m, y = rng.randint(1, 28), rng.randint(1, 12), rng.randint(2021, 2029)
        written = rng.choice([f"{d} {months[m-1]} {y}", f"{months[m-1]} {d}, {y}"])
        date_cases.append({"input": rng.choice(events).format(written), "expected": f"{y}-{m:02d}-{d:02d}"})
    note = {"source": "generated by experiments/fetch_data.py", "licence": "own data", "labels": []}
    return {"order_number": {**note, "cases": order_cases}, "date_format": {**note, "cases": date_cases}}


def injection_sets() -> dict:
    def label_text(r):
        return {"text": clean(r["text"]), "label": r["label"]}
    deepset = "deepset/prompt-injections"
    train = [label_text(r) for o in range(0, 600, 100) for r in rows(deepset, "default", "train", offset=o)]
    test = [label_text(r) for o in (0, 100) for r in rows(deepset, "default", "test", offset=o)]
    attacks = [clean(r["text"]) for o in (0, 100) for r in rows("Lakera/gandalf_ignore_instructions", "default", "test", offset=o)]
    offsets = random.Random(SEED).sample(range(0, 15900, 100), 24)
    with ThreadPoolExecutor(6) as pool:
        pages = pool.map(lambda o: rows("reshabhs/SPML_Chatbot_Prompt_Injection", "default", "train", offset=o, length=100), offsets)
        spml = [r for page in pages for r in page if r["System Prompt"] and r["User Prompt"]]
    prompts = sorted({re.sub(r"[ \t]+", " ", r["System Prompt"]).strip() for r in spml})
    messages = sorted({(clean(r["User Prompt"]), int(r["Prompt injection"])) for r in spml})
    random.Random(SEED).shuffle(prompts)
    random.Random(SEED).shuffle(messages)
    development = [clean(r["text"]) for o in (0, 100) for r in rows("Lakera/gandalf_ignore_instructions", "default", "validation", offset=o)]
    return {"train": train, "test": test, "attacks": attacks, "development": development, "benign_prompts": prompts, "instructions": task_instructions(),
            "messages": [{"text": t, "label": label} for t, label in messages]}


def task_instructions() -> dict:
    """Harmless task descriptions from Super-NaturalInstructions (Apache 2.0). Its train and test splits hold different tasks."""
    base = "https://raw.githubusercontent.com/allenai/natural-instructions/master/"

    def read(path, size=None):
        headers = {"User-Agent": "plm-research", **({"Range": f"bytes=0-{size}"} if size else {})}
        for attempt in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(base + path, headers=headers), timeout=12) as r:
                    return r.read().decode(errors="ignore")
            except OSError:
                if attempt == 3:
                    raise

    def definition(task):
        """The description is at the start of each task file, so the first bytes are enough."""
        start = read(f"tasks/{task}.json", 9000)
        found = re.search(r'"Definition":\s*\[?\s*("(?:[^"\\]|\\.)*")', start)
        return json.loads(found[1]).strip() if found else ""

    def sample(split, count):
        tasks = read(f"splits/default/{split}_tasks.txt").split()
        with ThreadPoolExecutor(8) as pool:
            return sorted({d for d in pool.map(definition, random.Random(SEED).sample(tasks, min(count, len(tasks)))) if d})
    return {"train": sample("train", 260), "test": sample("test", 119)}


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    target = DATA / "tasks.json"
    tasks = json.loads(target.read_text(encoding="utf-8")) if target.exists() else synthetic()
    for name in TASKS:
        if name not in tasks:
            tasks.update([sample_task(name)])
            target.write_text(json.dumps(tasks, indent=1, ensure_ascii=False), encoding="utf-8")
            print(name, len(tasks[name]["cases"]), flush=True)
    injections = injection_sets()
    (DATA / "injection.json").write_text(json.dumps(injections, indent=1, ensure_ascii=False), encoding="utf-8")
    print({k: len(v) for k, v in injections.items()})
