#!/usr/bin/env python3
"""update.json-এ আসল SHA-256 আর আকার বসিয়ে দেয়।

হাতে হ্যাশ কপি করতে গেলেই ভুল হয়, আর একটা অক্ষর ভুল হলে সবার ফোনে
আপডেটটা যাচাইয়ে আটকে যাবে। তাই চূড়ান্ত APK বানানোর পর এটা চালালেই
ফাইলটা নিজে মেপে update.json ঠিক করে দেবে। contentPacks যা ছিল তাই থাকবে।

ব্যবহার:
  # এখনকার v2.0-এর হ্যাশ বসাতে (সংস্করণ update.json-এ যা আছে তাই থাকবে)
  python3 make-update.py ../TasbihPath.apk

  # নতুন সংস্করণ ছাড়তে
  python3 make-update.py ../TasbihPath.apk --version-code 4 --version-name 2.1 \\
      --notes "কী বদলেছে, বাংলায়।"

  # content pack যোগ করতে (ফাইলটা content/ ফোল্ডারে রেখে)
  python3 make-update.py --pack content/tafsir-kahf.json

APK-র ঠিকানা ট্যাগ থেকে নিজেই তৈরি হয় (v<versionName>), তাই GitHub-এ
রিলিজ বানানোর সময় ট্যাগটা ঠিক ওই নামেই দিতে হবে, আর APK ফাইলের নাম
রাখতে হবে TasbihPath.apk।
"""
import argparse
import hashlib
import json
import pathlib
import sys

REPO = "itknowledgeacademy62-ai/tasbih-path"
HERE = pathlib.Path(__file__).resolve().parent
UPDATE = HERE / "update.json"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load():
    if UPDATE.exists():
        return json.loads(UPDATE.read_text(encoding="utf-8"))
    return {"contentPacks": []}


def save(data):
    UPDATE.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def add_pack(data, pack_path):
    path = pathlib.Path(pack_path)
    if not path.exists():
        sys.exit(f"প্যাকের ফাইল পাওয়া গেল না: {path}")
    pack = json.loads(path.read_text(encoding="utf-8"))
    for key in ("id", "titleBn", "version", "kind"):
        if key not in pack:
            sys.exit(f"প্যাকের ফাইলে '{key}' নেই — অ্যাপ এটা নেবে না।")
    if pack.get("format") != "tasbih-content-pack":
        sys.exit('প্যাকের ফাইলে "format": "tasbih-content-pack" থাকতে হবে।')
    if pack["kind"] not in ("tafsir", "dua", "hadith"):
        sys.exit("kind হতে হবে tafsir, dua বা hadith।")
    entry = {
        "id": pack["id"],
        "titleBn": pack["titleBn"],
        "version": pack["version"],
        "url": f"https://raw.githubusercontent.com/{REPO}/main/content/{path.name}",
        # পেজ ডাউনলোড করা লেখাটার হ্যাশ নেয়, তাই ফাইলের বাইটের হ্যাশই ঠিক,
        # যতক্ষণ ফাইলটা UTF-8-এ থাকে আর লাইন-ভাঙা বদলানো না হয়।
        "sha256": sha256(path),
        "kind": pack["kind"],
    }
    packs = [p for p in data.get("contentPacks", []) if p.get("id") != entry["id"]]
    packs.append(entry)
    data["contentPacks"] = packs
    print(f"প্যাক বসল: {entry['id']} v{entry['version']}  {entry['sha256'][:16]}…")
    print("মনে রাখবেন: ফাইলটা GitHub-এ content/ ফোল্ডারে তুলতে হবে, "
          "আর তোলার সময় লাইন-ভাঙা বদলে গেলে হ্যাশ মিলবে না।")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("apk", nargs="?", help="চূড়ান্ত TasbihPath.apk")
    ap.add_argument("--version-code", type=int)
    ap.add_argument("--version-name")
    ap.add_argument("--notes", help="ব্যবহারকারীরা যে বাংলা লেখাটা দেখবে")
    ap.add_argument("--tag", help="GitHub রিলিজের ট্যাগ (ডিফল্ট v<versionName>)")
    ap.add_argument("--pack", help="content pack-এর JSON ফাইল")
    args = ap.parse_args()

    data = load()
    if args.pack:
        add_pack(data, args.pack)
    if not args.apk and not args.pack:
        ap.error("APK-র পথ দিন, নয়তো --pack দিন।")

    if args.apk:
        apk = pathlib.Path(args.apk)
        if not apk.exists():
            sys.exit(f"APK পাওয়া গেল না: {apk}")
        if args.version_code:
            old = data.get("versionCode", 0)
            if args.version_code < old:
                sys.exit(f"versionCode পেছনে যাচ্ছে ({old} → {args.version_code})। "
                         "Android পুরোনো সংস্করণ বসাতে দেবে না, অ্যাপও এটাকে আপডেট বলবে না।")
            data["versionCode"] = args.version_code
        if args.version_name:
            data["versionName"] = args.version_name
        if args.notes:
            data["notesBn"] = args.notes
        if not data.get("versionCode") or not data.get("versionName"):
            sys.exit("--version-code আর --version-name লাগবে।")
        tag = args.tag or f"v{data['versionName']}"
        data["apkUrl"] = (f"https://github.com/{REPO}/releases/download/"
                          f"{tag}/TasbihPath.apk")
        data["sha256"] = sha256(apk)
        data["sizeBytes"] = apk.stat().st_size
        print(f"সংস্করণ {data['versionName']} (versionCode {data['versionCode']})")
        print(f"  আকার   {data['sizeBytes']} বাইট ({data['sizeBytes']/1048576:.1f} MB)")
        print(f"  SHA-256 {data['sha256']}")
        print(f"  ঠিকানা  {data['apkUrl']}")
        print(f"\nGitHub-এ রিলিজের ট্যাগ দিতে হবে ঠিক '{tag}', "
              "আর APK ফাইলের নাম TasbihPath.apk।")
        print("ক্রমটা জরুরি: আগে রিলিজে APK তুলুন, তারপর update.json। "
              "উল্টো করলে মাঝখানের সময়টায় সবাই আপডেটের খবর পাবে, কিন্তু ফাইলটা পাবে না।")

    data.setdefault("contentPacks", [])
    # ঘরগুলো পড়ার সুবিধার ক্রমে রাখা
    order = ["versionCode", "versionName", "notesBn", "apkUrl", "sha256",
             "sizeBytes", "contentPacks"]
    save({k: data[k] for k in order if k in data} |
         {k: v for k, v in data.items() if k not in order})
    print(f"\nলেখা হলো: {UPDATE}")


if __name__ == "__main__":
    main()
