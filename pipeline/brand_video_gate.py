"""
Official Manufacturer Video Verification Gate (`pipeline/brand_video_gate.py`).

Enforces User Requirement #2:
  - Only accept clean official brand/manufacturer promotional or product videos.
  - Reject user-filmed reviews, third-party shop videos with watermarks/phone banners
    (e.g., TechMall, Chube Review, Cân Hoàng Gia, Cân Bidica), and cross-brand/wrong-model clips.
  - If a SKU has no verified official brand footage, M1 disqualifies it (`NO_CLEAN_OFFICIAL_FOOTAGE`).
"""
from __future__ import annotations

import json
import re
import ssl
import subprocess
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from pipeline.core_resilience import MacOSLegacyRuntime, atomic_write_json, safe_load_json
from pipeline.schemas_m0 import YouTubeEvidenceClip
from pipeline.schemas_m1_5 import normalize_sku_key

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
WHITELIST_PATH = DATA_DIR / "brand_channel_whitelist.json"
BLACKLIST_VIDEO_IDS_PATH = DATA_DIR / "blacklisted_video_ids.json"

# Hard-blocked non-product / entertainment / movie / CapCut / gaming keywords in video titles or channel names
FORBIDDEN_NON_PRODUCT_KEYWORDS: set[str] = {
    "war", "battle", "soldier", "army", "military", "tank", "combat", "weapon",
    "movie", "movies", "film", "films", "trailer", "teaser", "cinema", "netflix",
    "capcut", "tiktok", "douyin", "edit", "edits", "amv", "fmv", "gmv",
    "gameplay", "walkthrough", "esports", "valorant", "pubg", "minecraft", "roblox", "fortnite",
    "music", "song", "songs", "remix", "ost", "lyrics", "karaoke", "concert",
    "anime", "manga", "cartoon", "meme", "memes", "funny", "prank", "comedy", "drama",
    "episode", "season", "vlog", "reaction", "podcast",
    "phim", "chien tranh", "hoat hinh", "nhac", "bai hat", "hai huoc", "review phim", "tom tat phim",
}

# Mandatory product / appliance / cleaning domain anchor keywords (at least 1 whole word/phrase must appear in dynamic video titles)
PRODUCT_ANCHOR_KEYWORDS: Tuple[str, ...] = (
    "duster", "vacuum", "cleaner", "cleaning", "blower", "compressed air", "suction", "cordless",
    "mattress", "mite", "dust mite", "uv", "sterilize", "sanitizing",
    "scrubber", "spin scrubber", "brush", "bathroom", "tile",
    "mop", "spray mop", "spin mop", "flat mop", "bucket", "floor", "sweep", "wiper", "window", "glassvac",
    "spot", "spotclean", "carpet", "upholstery", "sofa", "stain",
    "trash", "trash can", "bin", "garbage", "sensor", "touchless",
    "dispenser", "soap", "foam", "handwash",
    "lint", "lint remover", "fabric shaver", "shaver", "fuzz",
    "ultrasonic", "glasses", "jewelry", "watch", "eraclean",
    "steamer", "garment", "iron", "ironing", "steam", "foldable",
    "purifier", "hepa", "air", "filter", "dehumidifier", "humidifier", "diffuser", "aroma", "mist",
    "dryer", "clothes", "shoe", "deodorizer", "hair dryer", "ionic", "high speed",
    "fan", "circulator", "cooling", "portable", "rechargeable",
    "mosquito", "swatter", "trap", "bug", "insect",
    "kettle", "boiling", "thermos", "cup",
    "light", "lamp", "led", "night light", "closet", "motion",
    "flosser", "water flosser", "irrigator", "oral", "sonicare",
    "sealer", "vacuum sealer", "packaging", "preservation",
    "appliance", "appliances", "gadget", "home", "unboxing", "unbox",
    "may hut", "hut bui", "giuong nem", "mat bui", "diet khuan",
    "choi co", "co nha tam", "co rua", "cay lau", "lau nha", "phun suong", "tu vat",
    "giat tham", "giat sofa", "thung rac", "cam ung", "tao bot", "xa phong", "rua tay", "rua chen",
    "cat long xu", "long xu", "sieu am", "rua kinh", "lau kinh", "gat kinh", "may thoi", "phan luc",
    "ban ui", "ban la", "hoi nuoc", "hut am", "chong nom", "loc khong khi", "bui min",
    "say giay", "say quan ao", "tu say", "quat", "tuan hoan", "doi luu", "quat tich dien",
    "tao am", "tinh dau", "bat muoi", "vot muoi", "den bat muoi",
    "binh dun", "am sieu toc", "am dun", "say toc", "ion am", "den cam bien", "tam nuoc",
    "gia dung", "ve sinh", "nha cua", "nha tam", "phong ngu", "hut chan khong",
)

# Short brand names that collide with common words / movie / wildlife / gaming channels on YouTube
AMBIGUOUS_SHORT_BRANDS: set[str] = {
    "bear", "mi", "delux", "simplus", "joyoung", "midea", "shark", "tiger", "comet", "eko",
}

# Closed vocabulary of official manufacturer regional / division / corporate tokens
OFFICIAL_CHANNEL_SUFFIX_TOKENS: set[str] = {
    "official", "global", "international", "worldwide", "corp", "corporation",
    "inc", "group", "co", "ltd", "store", "shop", "flagship", "and",
    "home", "living", "lifestyle", "life", "care", "clean", "cleaning",
    "appliances", "appliance", "tech", "technology", "electronics", "smart",
    "robotics", "kitchen", "health", "personal", "beauty", "air", "gia", "dung",
    "vietnam", "viet", "nam", "vn", "uk", "us", "usa", "america",
    "europe", "eu", "de", "germany", "fr", "france", "italia", "italy",
    "espana", "spain", "polska", "nl", "jp", "japan", "kr", "korea",
    "sg", "singapore", "my", "malaysia", "th", "thailand", "id", "indonesia",
    "ph", "philippines", "australia", "au", "india", "in", "canada", "ca",
    "asia", "sea", "mena", "latam", "brasil", "brazil",
}
AMBIGUOUS_BRAND_MANDATORY_TOKENS: set[str] = {
    "official", "appliances", "appliance", "home", "clean", "cleaning",
    "vietnam", "vn", "global", "corporation", "store", "gia", "dung", "electronics",
}


def _norm_text(s: str) -> str:
    s = (s or "").replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", s)
    ascii_str = "".join(c for c in nfkd if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", ascii_str).strip()


def _has_whole_word(haystack_norm: str, needle_norm: str) -> bool:
    if not haystack_norm or not needle_norm:
        return False
    return bool(re.search(rf"\b{re.escape(needle_norm)}\b", haystack_norm))


class OfficialBrandVideoGate:
    """Validates and resolves official brand YouTube videos for candidate SKUs."""

    def __init__(
        self,
        whitelist_path: Path = WHITELIST_PATH,
        blacklist_path: Path = BLACKLIST_VIDEO_IDS_PATH,
    ) -> None:
        self.whitelist_path = whitelist_path
        self.blacklist_path = blacklist_path
        self.data = self._load()

    def _load_blacklist_map(self) -> Dict[str, Any]:
        raw = safe_load_json(self.blacklist_path, lambda: {"blacklisted_videos": {}})
        if isinstance(raw, dict) and isinstance(raw.get("blacklisted_videos"), dict):
            return raw["blacklisted_videos"]
        return {}

    def is_video_blacklisted(self, video_id: str) -> bool:
        if not video_id:
            return True
        return video_id in self._load_blacklist_map()

    def blacklist_video_id(self, video_id: str, reason_vi: str, script_id: str = "") -> None:
        """Permanently blacklist a bad YouTube video_id and delete its local cached MP4/scan files."""
        if not video_id:
            return
        import datetime as dt

        raw = safe_load_json(self.blacklist_path, lambda: {"blacklisted_videos": {}})
        if not isinstance(raw, dict):
            raw = {"blacklisted_videos": {}}
        bmap = raw.setdefault("blacklisted_videos", {})
        bmap[video_id] = {
            "video_id": video_id,
            "reason_vi": reason_vi,
            "script_id": script_id,
            "blacklisted_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        }
        atomic_write_json(self.blacklist_path, raw)

        # Purge cached files for this video_id from m4_video_cache and brand_official_cache
        for cache_folder in (DATA_DIR / "m4_video_cache", DATA_DIR / "brand_official_cache"):
            if cache_folder.exists():
                for fp in cache_folder.glob(f"{video_id}.*"):
                    try:
                        fp.unlink(missing_ok=True)
                    except OSError:
                        pass

    def _load(self) -> Dict[str, Any]:
        if not self.whitelist_path.exists():
            return {
                "official_brand_channels": {},
                "blocked_third_party_channel_keywords": [],
                "curated_official_videos": {},
                "verified_clean_shot_intervals": {},
            }
        try:
            return json.loads(self.whitelist_path.read_text(encoding="utf-8"))
        except Exception:
            return {
                "official_brand_channels": {},
                "blocked_third_party_channel_keywords": [],
                "curated_official_videos": {},
                "verified_clean_shot_intervals": {},
            }

    def is_official_brand_clip(
        self,
        clip: YouTubeEvidenceClip,
        brand: str,
        model_code: Optional[str] = None,
        extra_description: str = "",
    ) -> bool:
        """
        Return True ONLY if `clip` comes from the brand's official channel (or explicitly
        whitelisted authorized distributor) and its title/description matches the exact SKU model.
        """
        brand_norm = _norm_text(brand)
        if not brand_norm or brand_norm in ("oem", "generic"):
            return False

        if self.is_video_blacklisted(clip.video_id):
            return False

        # 1. Check curated official video IDs first
        curated_map = self.data.get("curated_official_videos") or {}
        for _, clip_list in curated_map.items():
            for item in clip_list:
                if item.get("video_id") == clip.video_id:
                    if brand_norm in _norm_text(item.get("channel", "")) or brand_norm in _norm_text(item.get("title", "")):
                        return True

        channel_norm = _norm_text(clip.channel)
        title_norm = _norm_text(clip.title)
        desc_norm = _norm_text(extra_description or "")
        is_short_clip = "/shorts/" in (clip.url or "")
        searchable_norm = f"{title_norm} {desc_norm}".strip() if is_short_clip else title_norm
        if not channel_norm or not title_norm:
            return False

        # 2. Hard block non-product entertainment / war / movie / CapCut / gaming videos
        for bad_kw in FORBIDDEN_NON_PRODUCT_KEYWORDS:
            if _has_whole_word(title_norm, bad_kw) or _has_whole_word(channel_norm, bad_kw):
                return False

        # 3. Hard block third-party shops / review channels
        blocked_kws = self.data.get("blocked_third_party_channel_keywords") or []
        for kw in blocked_kws:
            kw_norm = _norm_text(kw)
            if kw_norm and (kw_norm in channel_norm or kw_norm in title_norm):
                return False

        # Reject obvious user-review / comparison titles
        review_markers = ("so sanh", "top 5", "top 10", "after 2 years", "sau 2 nam", "co nen mua")
        if any(m in title_norm for m in review_markers):
            return False

        # 4. Verify channel matches official brand channel OR authorized distributor whitelist
        official_map: Dict[str, List[str]] = self.data.get("official_brand_channels") or {}
        auth_dist_map: Dict[str, List[str]] = self.data.get("authorized_distributor_channels") or {}
        allowed_channels = official_map.get(brand_norm, []) or official_map.get(brand.lower().strip(), [])
        dist_channels = auth_dist_map.get(brand_norm, []) or auth_dist_map.get(brand.lower().strip(), [])
        allowed_norms = {_norm_text(ch) for ch in allowed_channels if ch}
        dist_norms = {_norm_text(ch) for ch in dist_channels if ch}
        if allowed_channels and brand_norm not in AMBIGUOUS_SHORT_BRANDS:
            allowed_norms.add(brand_norm)

        is_verified_channel = channel_norm in allowed_norms or channel_norm in dist_norms
        if not is_verified_channel:
            # Multi-suffix official channel grammar (e.g. 'Philips Home Living VN', 'Dreame Tech Vietnam', 'Xiaomi Official Store')
            base_prefixes = {brand_norm} | {n for n in allowed_norms if n}
            for pref in base_prefixes:
                if channel_norm.startswith(f"{pref} "):
                    rem_tokens = channel_norm[len(pref):].strip().split()
                    if rem_tokens and all(tok in OFFICIAL_CHANNEL_SUFFIX_TOKENS for tok in rem_tokens):
                        if brand_norm in AMBIGUOUS_SHORT_BRANDS:
                            if any(tok in AMBIGUOUS_BRAND_MANDATORY_TOKENS for tok in rem_tokens):
                                is_verified_channel = True
                                break
                        elif allowed_channels or any(tok in ("official", "global", "vietnam", "vn") for tok in rem_tokens):
                            is_verified_channel = True
                            break

        if not is_verified_channel:
            return False

        # 5. For ambiguous short brand channels (like "Bear", "Mi", "Shark", "Tiger", "Comet"), require explicit official channel suffix
        if brand_norm in AMBIGUOUS_SHORT_BRANDS and channel_norm in ("bear", "mi", "delux", "shark", "tiger", "comet", "eko"):
            return False

        # 6. Whole-Word Model / Brand Verification (STRICT against wrong-appliance clips from the same brand!)
        has_brand_in_title = _has_whole_word(searchable_norm, brand_norm)
        model_norm = _norm_text(model_code or "")
        model_tokens = [
            t for t in model_norm.split()
            if (len(t) >= 3 or (len(t) == 2 and any(ch.isdigit() for ch in t)))
            and t not in ("series", "pro", "plus", "mini", "max", "lite", "gen", "new")
        ]
        alnum_id_tokens = [t for t in model_tokens if any(ch.isdigit() for ch in t) and any(ch.isalpha() for ch in t)]
        word_model_tokens = [t for t in model_tokens if t not in alnum_id_tokens]
        matched_exact_alnum_id = False

        if alnum_id_tokens:
            text_compact = searchable_norm.replace(" ", "")
            has_exact_id = any(
                _has_whole_word(searchable_norm, tok)
                or (len(tok) >= 4 and tok in text_compact)
                or f"{brand_norm}{tok}" in text_compact
                for tok in alnum_id_tokens
            )
            if not has_exact_id:
                for tok in alnum_id_tokens:
                    m_digits = re.search(r"([1-9])\d{3}$", tok)
                    if m_digits:
                        ser = f"{m_digits.group(1)}000"
                        if f"series {ser}" in searchable_norm or f"{ser} series" in searchable_norm:
                            has_exact_id = True
                            break
            if not has_exact_id:
                return False
            matched_exact_alnum_id = True
        elif word_model_tokens:
            matched_cnt = sum(1 for tok in word_model_tokens if _has_whole_word(searchable_norm, tok))
            if matched_cnt < min(2, len(word_model_tokens)):
                return False
        elif not has_brand_in_title and brand_norm not in channel_norm:
            return False

        # 7. Mandatory Product Anchor Keyword Gate (for official `/shorts/` that already matched an exact
        # alphanumeric SKU model code like 'Z30' or 'STH5030', short 3-word titles need not repeat 'vacuum')
        if not (is_short_clip and matched_exact_alnum_id):
            if not any(_has_whole_word(searchable_norm, anchor) for anchor in PRODUCT_ANCHOR_KEYWORDS):
                return False

        return True

    def is_clean_native_9x16_short(
        self,
        clip: YouTubeEvidenceClip,
        brand: str,
        model_code: Optional[str] = None,
        extra_description: str = "",
    ) -> bool:
        """
        100% Copyright-Safe Native 9:16 Short Gate:
        Strictly accepts `/shorts/` ONLY from verified Official Brand Channels or Authorized Distributors
        (blocks all random 3rd-party KOLs, MCNs, news outlets, and personal/affiliate reup channels to
        prevent Meta Rights Manager & YouTube Copyright Match claims).
        """
        if "/shorts/" not in (clip.url or ""):
            return False
        if not (12 <= int(clip.duration_sec or 0) <= 120):
            return False
        return self.is_official_brand_clip(clip, brand, model_code, extra_description=extra_description)

    def discover_native_9x16_shorts_for_sku(
        self,
        brand: str,
        model_code: Optional[str],
        max_clips: int = 4,
    ) -> List[YouTubeEvidenceClip]:
        """
        Directly harvests YouTube's `shortsLockupViewModel` (`/shorts/<id>`) shelf via HTTPS + `cacert.pem`
        (which `yt-dlp --flat-playlist` skips!), probes resolution (`height > width`), and returns ONLY
        100% copyright-safe Official Brand & Authorized Distributor Native 9:16 vertical Shorts.
        """
        brand_s = (brand or "").strip()
        model_s = (model_code or "").strip()
        if not brand_s or brand_s.lower() in ("oem", "generic"):
            return []

        ca_path = MacOSLegacyRuntime.resolve_ca_bundle_path()
        ssl_ctx = ssl.create_default_context(cafile=ca_path) if ca_path else ssl.create_default_context()
        queries = [
            f"{brand_s} {model_s} shorts".strip(),
            f"{brand_s} {model_s}".strip(),
        ]
        m_ser = re.search(r"([1-9])\d{3}$", _norm_text(model_s))
        if m_ser:
            queries.append(f"{brand_s} Series {m_ser.group(1)}000 shorts")

        short_ids: List[str] = []
        for q in queries:
            url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(q)
            try:
                req = urllib.request.Request(
                    url,
                    headers={
                        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
                        "Accept-Language": "en-US,en;q=0.9,vi;q=0.8",
                    },
                )
                html = urllib.request.urlopen(req, timeout=9, context=ssl_ctx).read().decode("utf-8", "ignore")
                for sid in re.findall(r"/shorts/([A-Za-z0-9_-]{11})", html):
                    if sid not in short_ids and not self.is_video_blacklisted(sid):
                        short_ids.append(sid)
            except Exception:
                continue

        official_shorts: List[YouTubeEvidenceClip] = []
        for sid in short_ids[:14]:
            if len(official_shorts) >= max_clips:
                break
            try:
                proc = subprocess.run(
                    ["yt-dlp", "--dump-json", "--no-download", "--no-playlist", f"https://www.youtube.com/shorts/{sid}"],
                    capture_output=True,
                    text=True,
                    timeout=14,
                )
                if proc.returncode != 0:
                    continue
                d = json.loads(proc.stdout)
                w = int(d.get("width") or 0)
                h = int(d.get("height") or 0)
                dur = int(d.get("duration") or 0)
                if h <= w or dur < 12 or dur > 120:
                    continue
                desc_txt = str(d.get("description") or "")[:600]
                clip_cand = YouTubeEvidenceClip(
                    video_id=sid,
                    url=f"https://www.youtube.com/shorts/{sid}",
                    title=str(d.get("title") or ""),
                    channel=str(d.get("channel") or d.get("uploader") or ""),
                    duration_sec=dur,
                    max_height=max(1080, h),
                    view_count=int(d.get("view_count") or 0),
                    matched_query=f"shorts:{brand_s} {model_s}".strip(),
                )
                if self.is_official_brand_clip(clip_cand, brand_s, model_s, extra_description=desc_txt):
                    official_shorts.append(clip_cand)
            except Exception:
                continue

        return official_shorts[:max_clips]

    def filter_and_resolve_official_clips(
        self,
        brand: str,
        model_code: Optional[str],
        candidate_id: str,
        raw_clips: List[YouTubeEvidenceClip],
    ) -> List[YouTubeEvidenceClip]:
        """
        Return verified product clips for `(brand, model_code, candidate_id)`, prioritizing
        Native 9:16 Shorts (`/shorts/`) FIRST so M4 renders 100% Full-Screen 9:16 with zero crop/zoom!
        """
        verified: List[YouTubeEvidenceClip] = []
        seen_ids: set[str] = set()

        sku_key = normalize_sku_key(brand, model_code, candidate_id)
        cand_key = re.sub(r"[^a-z0-9]+", "_", (candidate_id or "").lower()).strip("_")
        curated_map = self.data.get("curated_official_videos") or {}

        for key in (sku_key, cand_key):
            for item in curated_map.get(key, []):
                vid = item.get("video_id")
                if vid and vid not in seen_ids and not self.is_video_blacklisted(vid):
                    seen_ids.add(vid)
                    verified.append(YouTubeEvidenceClip.model_validate(item))

        for clip in raw_clips:
            if clip.video_id not in seen_ids and (
                self.is_official_brand_clip(clip, brand, model_code)
                or self.is_clean_native_9x16_short(clip, brand, model_code)
            ):
                seen_ids.add(clip.video_id)
                verified.append(clip)

        # Rank Native 9:16 Shorts (`/shorts/`) FIRST ahead of 16:9 horizontal clips!
        verified.sort(key=lambda c: (0 if "/shorts/" in (c.url or "") else 1))
        return verified

    def get_verified_clean_intervals(self, video_id: str) -> List[Tuple[float, float]]:
        intervals = (self.data.get("verified_clean_shot_intervals") or {}).get(video_id) or []
        out: List[Tuple[float, float]] = []
        for pair in intervals:
            if isinstance(pair, list) and len(pair) >= 2:
                out.append((float(pair[0]), float(pair[1])))
        return out

    def get_verified_clean_intervals_with_tags(self, video_id: str) -> List[Tuple[float, float, str]]:
        intervals = (self.data.get("verified_clean_shot_intervals") or {}).get(video_id) or []
        out: List[Tuple[float, float, str]] = []
        for pair in intervals:
            if isinstance(pair, list) and len(pair) >= 2:
                tag = str(pair[2]) if len(pair) >= 3 else ""
                out.append((float(pair[0]), float(pair[1]), tag))
        return out

    def estimate_sku_clean_footage_sec(
        self,
        brand: str,
        model_code: Optional[str],
        candidate_id: str,
        raw_clips: List[YouTubeEvidenceClip],
    ) -> float:
        """
        Estimate total non-overlapping clean official footage (in seconds) available for a SKU
        so M2 can scale script word count naturally without ever forcing M4 to loop/repeat video.
        """
        clips = self.filter_and_resolve_official_clips(brand, model_code, candidate_id, raw_clips)
        total_sec = 0.0
        for c in clips:
            ivs = self.get_verified_clean_intervals(c.video_id)
            if ivs:
                total_sec += sum(max(0.0, b - a) for a, b in ivs if b - a >= 1.5)
            else:
                total_sec += min(38.0, max(18.0, float(c.duration_sec or 45) * 0.55))
        return round(total_sec, 1)
