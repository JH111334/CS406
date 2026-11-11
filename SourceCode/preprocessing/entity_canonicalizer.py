"""Chuan hoa thuc the van hoa Viet Nam theo tu dien loi va sinh entity_id on dinh."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

CATEGORY_ENTITY_TYPES: dict[str, str] = {
    "am_thuc": "food",
    "doi_song_hang_ngay": "daily_scene",
    "giao_thong": "transport",
    "kien_truc": "landmark",
    "le_hoi": "festival",
    "nhac_cu": "instrument",
    "phong_canh": "landmark",
    "the_thao_truyen_thong": "sport_game",
    "thu_cong_my_nghe": "craft",
    "trang_phuc": "costume",
    "tro_choi_dan_gian": "sport_game",
    "van_hoa_dan_gian": "performing_art",
}

NOISE_EXACT: frozenset[str] = frozenset(
    {
        "người",
        "người phụ nữ",
        "người đàn ông",
        "phụ nữ",
        "đàn ông",
        "trẻ em",
        "em bé",
        "nhiều người",
        "một người",
        "hai người",
        "nhóm người",
        "khán giả",
        "người xem",
        "người dân",
        "du khách",
        "khách du lịch",
        "vận động viên",
        "nghệ sĩ",
        "diễn viên",
        "cây",
        "cây xanh",
        "cây cối",
        "lá",
        "lá cây",
        "hoa",
        "cỏ",
        "nước",
        "sông",
        "biển",
        "bầu trời",
        "trời",
        "mây",
        "núi",
        "đất",
        "đá",
        "nền",
        "ánh sáng",
        "bóng râm",
        "không gian",
        "phong cảnh",
        "cảnh vật",
        "cảnh quan",
        "hình ảnh",
        "bức ảnh",
        "ảnh",
        "đường",
        "đường phố",
        "nhà",
        "nhà cửa",
        "tòa nhà",
        "tường",
        "cửa",
        "cửa sổ",
        "bàn",
        "ghế",
        "bàn gỗ",
        "bàn ăn bằng gỗ",
        "sân khấu",
        "mặt đất",
        "trang phục",
        "trang phục truyền thống",
        "trang phục dân tộc",
        "quần áo",
        "váy",
        "áo",
        "mũ",
        "giày",
        "dép",
        "túi",
        "balo",
        "đồ vật",
        "vật dụng",
        "dụng cụ",
        "nguyên liệu",
        "thức ăn",
        "đồ ăn",
        "món ăn",
        "ẩm thực",
        "món ăn truyền thống",
        "văn hóa",
        "truyền thống",
        "việt nam",
        "cờ",
        "biểu tượng",
        "poster",
        "biểu ngữ",
        "biểu ngữ lễ hội",
        "biểu đồ",
        "biểu đồ thống kê",
        "chữ",
        "văn bản",
        "không rõ",
        "unknown",
        "xanh",
        "đỏ",
        "vàng",
        "trắng",
        "đen",
        "nâu",
        "tím",
        "hồng",
        "xám",
        "đàn",
        "tượng",
        "lửa",
        "lúa",
        "chợ",
        "diều",
        "kiến trúc",
        "lễ hội",
        "mặc trang phục",
        "người dân tộc thiểu số",
        "dân tộc thiểu số",
        "tộc thiểu số",
        "thiểu số",
        "dân tộc",
        "gia đình",
        "hà nội",
        "ninh bình",
        "việt",
        "nam",
        "đồ thủ công",
        "sản phẩm thủ công",
        "cổng chính",
        "sài gòn",
        "giỏ",
        "hình trái tim",
        "hình rồng",
        "cảnh giao thông",
        "cảnh giao thông đường phố",
        "cảnh quan thiên nhiên",
        "thiên nhiên",
        "giao thông",
        "giao thông đường phố",
        "người nông dân",
        "người mẹ",
        "người chơi",
        "người bán hàng",
        "người chèo thuyền",
        "người biểu diễn",
        "người điều khiển",
        "người điều khiển bò",
        "người chăn trâu",
        "người dân đang chèo thuyền",
        "người đang biểu diễn múa",
        "người đang ngồi trên xe máy",
        "người dân chèo thuyền",
        "chèo thuyền",
        "chèo thuyền trên sông",
        "thuyền du lịch trên sông",
        "kiến trúc đô thị hà nội",
        "sân khấu biểu diễn",
        "sân khấu lễ hội",
        "thức ăn đường phố",
        "nhiều món ăn",
        "món ăn việt nam",
        "cách thức buôn bán trên sông",
        "đang biểu diễn múa",
        "biểu diễn múa",
        "biển số xe",
        "làng nghề",
        "trái tim",
    }
)

SECONDARY_ACCESSORIES: frozenset[str] = frozenset(
    {
        "nước chấm",
        "nước mắm",
        "tương ớt",
        "dùi đàn",
        "dùi trống",
        "rau sống",
        "rau thơm",
        "hành lá",
        "ngò gai",
        "ớt",
        "chanh",
        "tỏi",
        "lá chuối",
        "lá dong",
        "dây lạt",
        "lạt",
        "đũa",
        "muỗng",
        "thìa",
        "nĩa",
        "dao",
        "đĩa",
        "đĩa sứ",
        "bát",
        "chén",
        "tô",
        "ly",
        "cốc",
        "tách",
        "khay",
        "mâm",
        "mâm tre",
        "xửng hấp",
        "nồi",
        "chảo",
        "giá gỗ",
        "bao bì sản phẩm",
        "hộp",
        "túi nilon",
        "xe máy",
        "mũ bảo hiểm",
        "ô tô",
        "xe đạp",
        "thuyền",
        "bàn ghế",
        "hoa mai",
        "cành mai",
        "hoa đào",
        "cành đào",
        "hoa cúc",
        "hoa cúc vàng",
    }
)

BOILERPLATE_PREFIXES: tuple[str, ...] = (
    "đây là hình ảnh về ",
    "đây là hình ảnh chụp ",
    "đây là hình ảnh ",
    "đây là bức ảnh về ",
    "đây là bức ảnh chụp ",
    "đây là bức ảnh ",
    "đây là ảnh chụp ",
    "đây là món ăn ",
    "đây là món ",
    "đây là một chiếc ",
    "đây là một cái ",
    "đây là một con ",
    "đây là một cây ",
    "đây là một bộ ",
    "đây là một loại ",
    "đây là một ",
    "đây là ",
    "hình ảnh thể hiện ",
    "hình ảnh cho thấy ",
    "hình ảnh chụp lại ",
    "hình ảnh chụp ",
    "hình ảnh về ",
    "hình ảnh của ",
    "hình ảnh một chiếc ",
    "hình ảnh một ",
    "hình ảnh ",
    "bức ảnh chụp ",
    "bức ảnh về ",
    "bức ảnh ",
    "ảnh chụp ",
    "một bức ảnh về ",
    "một bức ảnh chụp ",
    "một bức ảnh ",
    "một góc nhìn về ",
    "một góc của ",
    "một góc ",
    "một phần của ",
    "một phần ",
    "một chiếc ",
    "một cái ",
    "một con ",
    "một cây ",
    "một chai ",
    "một tô ",
    "một bát ",
    "một đĩa ",
    "một ly ",
    "một cốc ",
    "một bó ",
    "một mâm ",
    "một cặp ",
    "một bộ ",
    "một khu ",
    "một nhóm ",
    "người phụ nữ mặc ",
    "phụ nữ mặc ",
    "người đàn ông mặc ",
    "đàn ông mặc ",
    "nam nữ mặc ",
    "trẻ em mặc ",
    "người mặc ",
    "mặc ",
    "người phụ nữ cầm ",
    "phụ nữ cầm ",
    "người cầm ",
    "cầm ",
    "người dân đang ",
    "người đang ",
    "người dân ",
    "người đang biểu diễn ",
    "người đang chèo ",
    "đang chèo ",
    "đang biểu diễn ",
    "đang ",
    "hình ảnh người dân ",
    "hình ảnh người ",
    "cảnh người dân ",
    "cảnh người ",
    "phụ nữ người ",
    "một ngôi ",
    "ngôi ",
    "một gian ",
    "gian ",
    "một góc ",
    "các loại ",
    "nhiều ",
    "cảnh quan ",
    "cảnh ",
    "chủ yếu là ",
    "một buổi biểu diễn ",
    "buổi biểu diễn ",
    "màn trình diễn ",
    "biểu diễn ",
    "cảnh diễn ",
    "cảnh đẹp của ",
    "phong cảnh của ",
    "phong cảnh ",
    "quá trình làm ",
    "quá trình ",
    "hoạt động ",
    "trò chơi ",
    "món ăn ",
    "món ",
    "loại ",
)

_PREFIX_RE = re.compile(
    r"^(?:" + "|".join(re.escape(p) for p in sorted(BOILERPLATE_PREFIXES, key=len, reverse=True)) + r")+",
    re.IGNORECASE,
)
_SUFFIX_RE = re.compile(
    r"(?:\s+(?:ở|tại|của)\s+(?:người\s+)?việt\s+nam|\s+truyền\s+thống(?:\s+(?:của\s+)?việt\s+nam)?|\s+việt\s+nam)$",
    re.IGNORECASE,
)
_PAREN_ANY_RE = re.compile(r"\([^)]*\)?")
_UNMATCHED_CLOSE_PAREN_RE = re.compile(r"^[^()]*\)")
_CLAUSE_SPLIT_RE = re.compile(r"\s*(?:,|;| và |\s+/\s+)\s*", re.IGNORECASE)
_SPACE_RE = re.compile(r"\s+")
_NUMERIC_OR_DATE_RE = re.compile(r"^(?:\d+(?:[/\-.,]\d+)*|\d+\s+năm\s+\d+|năm\s+\d+|\d+\s+âm\s+lịch)$", re.IGNORECASE)

SYNONYM_MAP: dict[str, str] = {
    "le quoc khanh": "Quốc khánh",
    "le quoc khanh 2/9": "Quốc khánh",
    "lễ quốc khánh 2/9": "Quốc khánh",
    "lễ quốc khánh": "Quốc khánh",
    "quoc khanh 2/9": "Quốc khánh",
    "quốc khánh 2/9": "Quốc khánh",
    "ngay quoc khanh 2/9": "Quốc khánh",
    "ngày quốc khánh 2/9": "Quốc khánh",
    "ngày quốc khánh": "Quốc khánh",
    "thúng chai": "Thuyền thúng",
    "xe xích lô": "Xích lô",
    "xích lô ba bánh": "Xích lô",
    "rối nước": "Múa rối nước",
    "hồ hoàn kiếm": "Hồ Gươm",
    "hồ gươm": "Hồ Gươm",
    "hồ gươm, hà nội": "Hồ Gươm",
    "bưu điện trung tâm sài gòn": "Bưu điện Thành phố Hồ Chí Minh",
    "bưu điện thành phố hồ chí minh": "Bưu điện Thành phố Hồ Chí Minh",
    "bưu điện sài gòn": "Bưu điện Thành phố Hồ Chí Minh",
    "cổng văn miếu quốc tử giám": "Văn Miếu Quốc Tử Giám",
    "văn miếu quốc tử giám": "Văn Miếu Quốc Tử Giám",
    "văn miếu – quốc tử giám": "Văn Miếu Quốc Tử Giám",
    "văn miếu - quốc tử giám": "Văn Miếu Quốc Tử Giám",
    "lễ hội trung thu": "Tết Trung thu",
    "tết trung thu": "Tết Trung thu",
    "tết nguyên đán": "Tết Nguyên Đán",
    "chợ nổi cái răng": "Chợ nổi Cần Thơ",
    "chợ nổi cần thơ": "Chợ nổi Cần Thơ",
    "nhà cổ hội an": "Phố cổ Hội An",
    "phố cổ hội an": "Phố cổ Hội An",
    "chùa cầu hội an": "Chùa Cầu Hội An",
    "bánh bơ lọc": "Bánh bột lọc",
    "cải luơng": "Cải lương",
    "múa rối nuớc": "Múa rối nước",
    "banh chung": "Bánh chưng",
    "bánh chưng tết": "Bánh chưng",
    "chả que hung yên": "Chả quế Hưng Yên",
    "chùa bai đinh": "Chùa Bái Đính",
    "chùa bái đính": "Chùa Bái Đính",
    "chùa bái đính, ninh bình": "Chùa Bái Đính",
    "chùa ba đen, tây ninh": "Chùa Bà Đen",
    "chùa ba đen": "Chùa Bà Đen",
    "chùa bà đen": "Chùa Bà Đen",
    "chùa mot cot": "Chùa Một Cột",
    "chùa một cột": "Chùa Một Cột",
    "biệt thự kiểu pháp": "Biệt thự Pháp",
    "lễ hội đấu trâu": "Lễ hội chọi trâu",
    "chèo opera": "Chèo",
    "mma": "MMA",
    "quyền anh": "Boxing",
    "bộ cồng chiêng": "Cồng chiêng",
    "trò chơi bịt mắt bắt dê": "Bịt mắt bắt dê",
    "trò chơi chuyền": "Chơi chuyền",
    "ao dai việt nam": "Áo dài",
    "áo dài việt nam": "Áo dài",
    "áo dài truyền thống": "Áo dài",
    "ceramic hue": "Gốm sứ Huế",
    "gốm sứ huế": "Gốm sứ Huế",
    "vịnh hạ long": "Vịnh Hạ Long",
    "vịnh hạ long, quảng ninh": "Vịnh Hạ Long",
    "hồ ba bể": "Hồ Ba Bể",
    "thác bản giốc": "Thác Bản Giốc",
    "phú quốc": "Đảo Phú Quốc",
    "đảo phú quốc": "Đảo Phú Quốc",
    "chợ đồng xuân": "Chợ Đồng Xuân",
    "bún chả hà nội": "Bún chả Hà Nội",
    "bánh căn phan thiết": "Bánh căn Phan Thiết",
    "bánh mì việt nam": "Bánh mì Việt Nam",
    "lễ hội gióng": "Lễ hội Gióng",
    "lễ hội kate": "Lễ hội Kate",
    "áo choàng lemur": "Áo choàng Lemur",
    "tháp rùa": "Tháp Rùa",
    "áo dài": "Áo dài",
    "đàn tranh": "Đàn tranh",
    "đàn bầu": "Đàn bầu",
    "đàn nguyệt": "Đàn nguyệt",
    "bàn thờ": "Bàn thờ",
    "làm nón lá": "Nón lá",
    "gói bánh chưng": "Bánh chưng",
    "nấu bánh chưng": "Bánh chưng",
    "làm bánh chưng": "Bánh chưng",
    "gói bánh": "Bánh chưng",
    "làm gốm": "Gốm sứ",
    "cảnh bán hàng rong": "Bán hàng rong",
    "bán hàng rong": "Bán hàng rong",
    "đồ judo": "Judo",
    "judo": "Judo",
    "võ judo": "Judo",
    "trận đấu kickboxing": "Kickboxing",
    "kickboxing": "Kickboxing",
    "xe ôm": "Xe ôm",
    "nhóm người lái xe grabbike": "GrabBike",
    "grabbike": "GrabBike",
    "taxi": "Taxi",
    "chợ truyền thống": "Chợ truyền thống",
    "khu chợ truyền thống": "Chợ truyền thống",
    "góc chợ truyền thống": "Chợ truyền thống",
    "chùa": "Chùa",
    "chùa việt nam": "Chùa",
    "đền hùng": "Đền Hùng",
    "thành đền hùng vương": "Đền Hùng",
    "khu di tích lịch sử - văn hóa thành đền hùng vương": "Đền Hùng",
    "khu di tích đền hùng": "Đền Hùng",
    "gia đình việt nam": "Gia đình Việt Nam",
    "một gia đình việt nam": "Gia đình Việt Nam",
    "bữa cơm gia đình": "Bữa cơm gia đình",
    "vẽ tranh trên lụa": "Tranh lụa",
    "tranh lụa": "Tranh lụa",
    "kẹo dân gian": "Kẹo dân gian",
    "kẹo truyền thống": "Kẹo dân gian",
    "trang phục khmer": "Trang phục Khmer",
    "trang phục của người khmer": "Trang phục Khmer",
    "trang phục la chí": "Trang phục La Chí",
    "người chăm trong trang phục": "Trang phục Chăm",
    "hoàng hôn trên biển": "Hoàng hôn trên biển",
}

FOLDER_CANONICAL_OVERRIDES: dict[str, str] = {
    "banh bao": "Bánh bao",
    "banh bot lọc": "Bánh bột lọc",
    "banh chay": "Bánh chay",
    "banh chung Tet": "Bánh chưng",
    "banh chung gù": "Bánh chưng gù",
    "banh cuốn": "Bánh cuốn",
    "banh căn Phan Thiet": "Bánh căn Phan Thiết",
    "banh day": "Bánh dày",
    "banh flan": "Bánh flan",
    "banh gai": "Bánh gai",
    "banh gio": "Bánh giò",
    "banh in": "Bánh in",
    "banh it": "Bánh ít",
    "banh khọt": "Bánh khọt",
    "banh mi Việt Nam": "Bánh mì Việt Nam",
    "banh pia": "Bánh pía",
    "banh ran": "Bánh rán",
    "banh trang nuớng": "Bánh tráng nướng",
    "banh tét": "Bánh tét",
    "banh xèo": "Bánh xèo",
    "bún chả Ha Noi": "Bún chả Hà Nội",
    "chả que Hung Yên": "Chả quế Hưng Yên",
    "chùa Mot Cot": "Chùa Một Cột",
    "chùa Bai Đinh": "Chùa Bái Đính",
    "chùa Ba Đen": "Chùa Bà Đen",
    "Văn Mieu Quốc Tử Giam": "Văn Miếu Quốc Tử Giám",
    "buu điện Sai Gòn": "Bưu điện Thành phố Hồ Chí Minh",
    "Hồ Guơm": "Hồ Gươm",
    "hat dân ca": "Hát dân ca",
    "múa rối nuớc": "Múa rối nước",
    "Cải luơng": "Cải lương",
    "lang dệt": "Làng dệt",
    "lang gốm": "Làng gốm",
    "lang chai": "Làng chài",
    "lang nghe Việt Nam": "Làng nghề Việt Nam",
    "ban tho gia tiên": "Bàn thờ gia tiên",
    "nuôi ca": "Nuôi cá",
    "công việc hang ngay": "Công việc hàng ngày",
    "bữa cơm gia đinh": "Bữa cơm gia đình",
    "gia đinh Việt Nam": "Gia đình Việt Nam",
    "nha bep Việt Nam": "Nhà bếp Việt Nam",
    "quan ca phê via hè": "Quán cà phê vỉa hè",
    "quan ăn đuong phố": "Quán ăn đường phố",
    "đoi sống thanh phố": "Đời sống thành phố",
    "nha truyen thống mien Tây": "Nhà truyền thống miền Tây",
    "phu Chu tịch": "Phủ Chủ tịch",
    "cầu Nhật Bản Hoi An": "Chùa Cầu Hội An",
    "Vietnamese zither": "Đàn tranh",
    "bamboo flute Vietnam": "Sáo trúc",
    "cyclo Vietnam": "Xích lô",
    "basket boat": "Thuyền thúng",
    "dragon boat Vietnam": "Thuyền rồng",
    "boat Mekong delta": "Xuồng ba lá",
    "Buffalo fighting festival": "Lễ hội chọi trâu",
    "ceramic Hue": "Gốm sứ Huế",
    "bronze casting": "Đúc đồng",
    "che tac bạc": "Chế tác bạc",
    "chieu cói": "Chiếu cói",
    "chạm go": "Chạm gỗ",
    "ao ba ba": "Áo bà ba",
    "ao choang lemur": "Áo choàng Lemur",
    "ao dai Việt Nam": "Áo dài",
    "ao dai cach tân": "Áo dài cách tân",
    "ao dai cuới": "Áo dài cưới",
    "bịt mat bat dê": "Bịt mắt bắt dê",
    "chơi chuyen": "Chơi chuyền",
    "ban bi": "Bắn bi",
    "ban no": "Bắn nỏ",
    "bóng ban Việt Nam": "Bóng bàn",
    "bóng chuyen bai biển Việt Nam": "Bóng chuyền bãi biển",
    "ném ga bông": "Ném gà bông",
    "Vietnamese family": "Gia đình Việt Nam",
    "judo Việt Nam": "Judo",
    "kickboxing Vietnam": "Kickboxing",
    "chùa Việt Nam": "Chùa",
    "traditional market": "Chợ truyền thống",
    "kẹo dân gian": "Kẹo dân gian",
    "trang phục Khmer": "Trang phục Khmer",
    "trang phục La Chi": "Trang phục La Chí",
    "đen Hùng": "Đền Hùng",
    "taxi Việt Nam": "Taxi",
}


@dataclass(frozen=True, slots=True)
class ExtractedLink:
    """Lien ket mot thuc the duoc trich tu anh kem nguon goc."""

    entity_id: str
    canonical_name: str
    role: str
    source_field: str
    raw_surface: str
    status: str


def normalize_nfc(text: str) -> str:
    """Chuan hoa Unicode NFC va gom khoang trang."""
    return _SPACE_RE.sub(" ", unicodedata.normalize("NFC", text or "").replace("_", " ")).strip()


def ascii_fold(text: str) -> str:
    """Bo dau tieng Viet de so khop an toan giua chuoi co dau va khong dau."""
    nfc = normalize_nfc(text).replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", nfc)
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn").casefold()


def diacritic_count(text: str) -> int:
    """Dem so ky tu dau va chu d trong chuoi tieng Viet."""
    nfc = normalize_nfc(text)
    marks = sum(1 for ch in unicodedata.normalize("NFD", nfc) if unicodedata.category(ch) == "Mn")
    return marks + sum(1 for ch in nfc if ch in "đĐ")


def has_vietnamese_diacritics(text: str) -> bool:
    """Kiem tra chuoi co chua ky tu tieng Viet co dau."""
    return diacritic_count(text) > 0


def is_safe_accent_upgrade(source: str, candidate: str) -> bool:
    """Chi cho phep bu dau cho tu khong dau, khong gop hai tu co dau khac nhau."""
    src_words = normalize_nfc(source).casefold().split()
    cand_words = normalize_nfc(candidate).casefold().split()
    if not src_words or len(src_words) != len(cand_words):
        return False
    if ascii_fold(source) != ascii_fold(candidate):
        return False
    for sw, cw in zip(src_words, cand_words):
        if sw != cw and has_vietnamese_diacritics(sw):
            return False
    return True


def make_entity_id(canonical_name: str) -> str:
    """Tao entity_id bat bien tu ten chuan hoa NFC."""
    slug = normalize_nfc(canonical_name).casefold()
    digest = hashlib.sha256(slug.encode("utf-8")).hexdigest()[:16]
    return f"ent_{digest}"


def format_display_name(phrase: str) -> str:
    """Viet hoa chu cai dau cho ten thuc the chuan."""
    cleaned = normalize_nfc(phrase).strip(" .,:;!?\"'()[]{}")
    if not cleaned:
        return ""
    if cleaned.isupper() and len(cleaned) <= 6:
        return cleaned
    return cleaned[0].upper() + cleaned[1:]


def strip_qa_boilerplate(raw_text: str) -> str:
    """Bo tien to cau tra loi VQA, dau ngoac du thua va hau to dia ly chung."""
    text = normalize_nfc(raw_text)
    if text.casefold() in NOISE_EXACT or text.casefold() in SECONDARY_ACCESSORIES:
        return text.strip(" .,:;!?\"'")
    text = _PAREN_ANY_RE.sub(" ", text)
    text = _UNMATCHED_CLOSE_PAREN_RE.sub(" ", text)
    text = _SPACE_RE.sub(" ", text).strip(" .,:;!?\"'()[]{}")
    text = _PREFIX_RE.sub("", text).strip(" .,:;!?\"'")
    if text.casefold() in SYNONYM_MAP:
        return text
    text = _SUFFIX_RE.sub("", text).strip(" .,:;!?\"'")
    return text


def canonicalize_phrase(raw_phrase: str) -> str:
    """Chuan hoa mot cum danh tu thuc the ve dang sach va ap dung tu dien dong nghia."""
    if normalize_nfc(raw_phrase).casefold() in NOISE_EXACT:
        return ""
    stripped = strip_qa_boilerplate(raw_phrase)
    if not stripped:
        return ""
    key = stripped.casefold()
    if key in SYNONYM_MAP:
        return SYNONYM_MAP[key]
    if not has_vietnamese_diacritics(key):
        folded = ascii_fold(key)
        if folded in SYNONYM_MAP:
            return SYNONYM_MAP[folded]
    else:
        for alias_key, target in SYNONYM_MAP.items():
            if is_safe_accent_upgrade(key, alias_key):
                return target
    return format_display_name(stripped)


def is_noise_or_generic(phrase: str) -> bool:
    """Loai bo tu nhieu nen, so/ngay thang va thanh phan phu gia."""
    norm = normalize_nfc(phrase).strip(" .,:;!?\"'()[]{}").casefold()
    if not norm or len(norm) < 2:
        return True
    if norm in NOISE_EXACT or norm in SECONDARY_ACCESSORIES:
        return True
    if _NUMERIC_OR_DATE_RE.fullmatch(norm):
        return True
    if sum(ch.isalpha() for ch in norm) < 2:
        return True
    if len(norm.split()) > 6:
        return True
    if any(norm.startswith(p) for p in ("một ", "hai ", "ba ", "bốn ", "năm ", "các ", "những ", "đang ")):
        return True
    return False


def split_candidate_phrases(text: str) -> list[str]:
    """Tach cum thuc the tu cau tra loi hoac danh sach ngan, giu nguyen ngay thang."""
    cleaned = strip_qa_boilerplate(text)
    if not cleaned:
        return []
    parts = [p.strip(" .,:;!?\"'()[]{}") for p in _CLAUSE_SPLIT_RE.split(cleaned) if p.strip()]
    results: list[str] = []
    for part in parts:
        cand = canonicalize_phrase(part)
        if cand and not is_noise_or_generic(cand):
            results.append(cand)
    return results


def pick_identification_qa(record: dict[str, Any]) -> tuple[str, str, str, str]:
    """Trich cau hoi 1 (nhan dien) va cau hoi 2 (mo ta chung) cho bang dau ra."""
    questions = record.get("questions") or []
    q1 = questions[0] if len(questions) >= 1 else {}
    for q in questions:
        qtype = str(q.get("question_type") or "").casefold()
        if "identification" in qtype:
            q1 = q
            break
    q2 = next((q for q in questions if q is not q1), {})
    return (
        normalize_nfc(str(q1.get("question") or "")),
        normalize_nfc(str(q1.get("answer") or "")),
        normalize_nfc(str(q2.get("question") or "")),
        normalize_nfc(str(q2.get("answer") or "")),
    )


def build_folder_consensus(records: list[dict[str, Any]]) -> dict[tuple[str, str], str]:
    """Suy dien ten thuc the tieng Viet chuan cho tung thu muc tu cac mau chat luong cao."""
    votes: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    all_keys: set[tuple[str, str]] = set()
    for row in records:
        cat = str(row.get("category") or "").strip()
        kw = normalize_nfc(str(row.get("keyword") or ""))
        if not cat or not kw:
            continue
        all_keys.add((cat, kw))
        meta = row.get("metadata") or {}
        if meta.get("annotation_quality") == "fallback":
            continue
        _, q1_ans, _, _ = pick_identification_qa(row)
        for cand in split_candidate_phrases(q1_ans):
            if has_vietnamese_diacritics(cand):
                votes[(cat, kw)][cand] += 2
        prim = (row.get("cultural_context") or {}).get("primary_cultural_objects") or []
        for obj in prim[:2]:
            if isinstance(obj, str):
                cand = canonicalize_phrase(obj)
                if cand and not is_noise_or_generic(cand) and has_vietnamese_diacritics(cand):
                    votes[(cat, kw)][cand] += 1

    consensus: dict[tuple[str, str], str] = {}
    for key in all_keys:
        _, kw = key
        if kw in FOLDER_CANONICAL_OVERRIDES:
            consensus[key] = FOLDER_CANONICAL_OVERRIDES[kw]
        elif votes[key]:
            top_name, count = votes[key].most_common(1)[0]
            if count >= 2:
                consensus[key] = top_name
        if key not in consensus and kw:
            fallback_name = canonicalize_phrase(kw)
            if fallback_name and not is_noise_or_generic(fallback_name):
                consensus[key] = fallback_name
    return consensus


class EntityCanonicalizer:
    """Bo may chuan hoa thuc the hai luot: khoa tu dien loi roi moi gan entity_id."""

    def __init__(
        self,
        kb_data: dict[str, Any],
        folder_consensus: dict[tuple[str, str], str],
    ) -> None:
        self._kb_by_fold: dict[str, dict[str, str]] = {}
        for _, entries in (kb_data or {}).items():
            if not isinstance(entries, dict):
                continue
            for raw_key, info in entries.items():
                if not isinstance(info, dict):
                    continue
                name = canonicalize_phrase(str(info.get("name") or raw_key))
                if not name:
                    continue
                self._kb_by_fold[ascii_fold(name)] = {
                    "canonical_name": name,
                    "description": normalize_nfc(str(info.get("description") or "")),
                    "cultural_significance": normalize_nfc(str(info.get("cultural_significance") or "")),
                }
        self._folder_consensus = folder_consensus
        self._accented_by_fold: dict[str, str] = {}
        for name in [*folder_consensus.values(), *FOLDER_CANONICAL_OVERRIDES.values()]:
            self._register_accent_form(name)
        for info in self._kb_by_fold.values():
            self._register_accent_form(info["canonical_name"])

        self._core_by_fold: dict[str, str] = {}
        self._core_by_lower: dict[str, str] = {}
        self._max_core_words = 1
        self._aliases: dict[str, set[str]] = defaultdict(set)
        self._category_counts: dict[str, Counter[str]] = defaultdict(Counter)
        self._names: dict[str, str] = {}

    def _register_accent_form(self, name: str) -> None:
        if has_vietnamese_diacritics(name):
            fold = ascii_fold(name)
            prev = self._accented_by_fold.get(fold)
            if prev is None or diacritic_count(name) > diacritic_count(prev):
                self._accented_by_fold[fold] = name

    def resolve_name(self, raw_surface: str) -> str:
        """Giai quyet cum tu tho ve ten thuc the chuan hoa NFC."""
        cand = canonicalize_phrase(raw_surface)
        if not cand:
            return ""
        folded = ascii_fold(cand)
        best = self._accented_by_fold.get(folded)
        if best and is_safe_accent_upgrade(cand, best) and diacritic_count(cand) < diacritic_count(best):
            return best
        return cand

    def fit_core_vocabulary(
        self,
        records: list[dict[str, Any]],
        *,
        min_support: int = 3,
    ) -> None:
        """Xay dung tu dien thuc the loi tu KB, folder consensus va cum lap >= min_support."""
        surface_counts: Counter[str] = Counter()
        for row in records:
            _, q1_ans, _, _ = pick_identification_qa(row)
            for cand in split_candidate_phrases(q1_ans):
                self._register_accent_form(cand)
                surface_counts[cand] += 1
            prim = (row.get("cultural_context") or {}).get("primary_cultural_objects") or []
            for obj in prim:
                if isinstance(obj, str):
                    for sub in split_candidate_phrases(obj):
                        self._register_accent_form(sub)
                        surface_counts[sub] += 1

        core_names: set[str] = set()
        for name in self._folder_consensus.values():
            if name and not is_noise_or_generic(name):
                core_names.add(self.resolve_name(name))
        for name in FOLDER_CANONICAL_OVERRIDES.values():
            if name and not is_noise_or_generic(name):
                core_names.add(self.resolve_name(name))
        for info in self._kb_by_fold.values():
            cname = info["canonical_name"]
            if cname and not is_noise_or_generic(cname):
                core_names.add(cname)
        for raw_name, count in surface_counts.items():
            if count >= min_support:
                resolved = self.resolve_name(raw_name)
                if resolved and not is_noise_or_generic(resolved):
                    core_names.add(resolved)

        self._core_by_fold = {}
        self._core_by_lower = {}
        max_words = 1
        for name in sorted(core_names, key=lambda n: (-diacritic_count(n), -surface_counts.get(n, 0), n)):
            low = name.casefold()
            self._core_by_lower[low] = name
            max_words = max(max_words, len(low.split()))
            fold = ascii_fold(name)
            if fold and fold not in self._core_by_fold:
                self._core_by_fold[fold] = name
        self._max_core_words = min(max_words, 6)

    def match_core_entity(self, phrase: str) -> str:
        """Anh xa cum tu hoac cau dai ve thuc the trong tu dien loi bang tra cuu n-gram an toan."""
        norm_raw = normalize_nfc(phrase).strip(" .,:;!?\"'()[]{}").casefold()
        if not norm_raw or norm_raw in NOISE_EXACT or norm_raw in SECONDARY_ACCESSORIES:
            return ""
        resolved = self.resolve_name(phrase)
        if resolved and not is_noise_or_generic(resolved):
            low = resolved.casefold()
            if low in self._core_by_lower:
                return self._core_by_lower[low]
            fold = ascii_fold(resolved)
            folded_hit = self._core_by_fold.get(fold)
            if folded_hit and (not has_vietnamese_diacritics(resolved) or is_safe_accent_upgrade(resolved, folded_hit)):
                return folded_hit

        scan_text = strip_qa_boilerplate(phrase) or normalize_nfc(phrase)
        words = [w.strip(".,:;!?\"'()[]{}") for w in scan_text.casefold().split()]
        words = [w for w in words if w]
        if not words:
            return ""
        n_words = len(words)
        max_len = min(self._max_core_words, n_words)
        min_ngram_len = 2 if n_words >= 3 else 1
        for length in range(max_len, min_ngram_len - 1, -1):
            for start in range(n_words - length + 1):
                ngram = " ".join(words[start : start + length])
                hit = self._core_by_lower.get(ngram)
                if not hit and not has_vietnamese_diacritics(ngram):
                    hit = self._core_by_fold.get(ascii_fold(ngram))
                if hit and not is_noise_or_generic(hit) and (length >= 2 or len(hit) >= 4):
                    return hit
        return ""

    def register_entity(self, canonical_name: str, raw_surface: str, category: str) -> str:
        """Dang ky thuc the vao catalog va dem tan suat category de chon entity_type dung."""
        eid = make_entity_id(canonical_name)
        self._names[eid] = canonical_name
        if raw_surface:
            self._aliases[eid].add(normalize_nfc(raw_surface))
        self._aliases[eid].add(canonical_name)
        if category:
            self._category_counts[eid][category] += 1
        return eid

    def extract_for_record(
        self,
        *,
        category: str,
        keyword: str,
        q1_answer: str,
        primary_cultural_objects: list[str],
        is_fallback: bool,
        has_vqa: bool,
        max_cultural_objects: int = 3,
    ) -> tuple[list[ExtractedLink], list[str]]:
        """Trich toi da 1-2 thuc the chinh va 3 vat the van hoa trong tu dien loi."""
        links: list[ExtractedLink] = []
        audit_reasons: list[str] = []
        seen_eids: set[str] = set()
        norm_kw = normalize_nfc(keyword)
        folder_key = (category, norm_kw)
        raw_consensus = (
            self._folder_consensus.get(folder_key)
            or FOLDER_CANONICAL_OVERRIDES.get(norm_kw)
            or self._accented_by_fold.get(ascii_fold(norm_kw))
            or canonicalize_phrase(norm_kw)
        )
        consensus_name = self.match_core_entity(raw_consensus) or self.resolve_name(raw_consensus)

        if not has_vqa:
            audit_reasons.append("MISSING_VQA_DISK_IMAGE")
            if consensus_name and not is_noise_or_generic(consensus_name):
                kw_clean = canonicalize_phrase(keyword)
                alias_surface = kw_clean if kw_clean and len(kw_clean.split()) <= 5 and not is_noise_or_generic(kw_clean) else consensus_name
                eid = self.register_entity(consensus_name, alias_surface, category)
                links.append(
                    ExtractedLink(
                        entity_id=eid,
                        canonical_name=consensus_name,
                        role="PRIMARY_SUBJECT",
                        source_field="folder_consensus",
                        raw_surface=keyword,
                        status="CANDIDATE_FOLDER_FALLBACK",
                    )
                )
            return links, audit_reasons

        if is_fallback:
            audit_reasons.append("FALLBACK_ANNOTATION")

        primary_pairs: list[tuple[str, str]] = []
        if not is_fallback:
            for cand in split_candidate_phrases(q1_answer):
                matched = self.match_core_entity(cand)
                if matched and not any(m == matched for m, _ in primary_pairs):
                    alias_surface = cand if len(cand.split()) <= 5 else matched
                    primary_pairs.append((matched, alias_surface))
            if not primary_pairs and q1_answer:
                matched_sentence = self.match_core_entity(q1_answer)
                if matched_sentence:
                    primary_pairs.append((matched_sentence, matched_sentence))
            primary_pairs = primary_pairs[:2]

        if not primary_pairs or is_fallback:
            if consensus_name and not is_noise_or_generic(consensus_name):
                kw_clean = canonicalize_phrase(keyword)
                alias_surface = kw_clean if kw_clean and len(kw_clean.split()) <= 5 and not is_noise_or_generic(kw_clean) else consensus_name
                eid = self.register_entity(consensus_name, alias_surface, category)
                seen_eids.add(eid)
                links.append(
                    ExtractedLink(
                        entity_id=eid,
                        canonical_name=consensus_name,
                        role="PRIMARY_SUBJECT",
                        source_field="folder_consensus" if is_fallback else "q1_fallback_to_folder",
                        raw_surface=q1_answer or keyword,
                        status="CANDIDATE_FALLBACK" if is_fallback else "CANDIDATE",
                    )
                )
            if not is_fallback and q1_answer:
                audit_reasons.append("Q1_UNMATCHED_CORE_VOCAB")
        else:
            for cname, alias_surface in primary_pairs:
                eid = self.register_entity(cname, alias_surface, category)
                if eid in seen_eids:
                    continue
                seen_eids.add(eid)
                links.append(
                    ExtractedLink(
                        entity_id=eid,
                        canonical_name=cname,
                        role="PRIMARY_SUBJECT",
                        source_field="q1_identification",
                        raw_surface=q1_answer,
                        status="CANONICAL_CANDIDATE",
                    )
                )

        obj_added = 0
        for raw_obj in primary_cultural_objects:
            if obj_added >= max_cultural_objects:
                break
            if not isinstance(raw_obj, str):
                continue
            for sub in split_candidate_phrases(raw_obj):
                if obj_added >= max_cultural_objects:
                    break
                cname = self.match_core_entity(sub)
                if not cname or is_noise_or_generic(cname):
                    continue
                alias_surface = sub if len(sub.split()) <= 5 else cname
                eid = self.register_entity(cname, alias_surface, category)
                if eid in seen_eids:
                    continue
                seen_eids.add(eid)
                kb_hit = ascii_fold(cname) in self._kb_by_fold
                links.append(
                    ExtractedLink(
                        entity_id=eid,
                        canonical_name=cname,
                        role="CULTURAL_OBJECT",
                        source_field="cultural_kb_match" if kb_hit else "primary_cultural_objects",
                        raw_surface=raw_obj,
                        status="CANONICAL_CANDIDATE",
                    )
                )
                obj_added += 1

        if links and consensus_name:
            primary_fold = ascii_fold(links[0].canonical_name)
            cons_fold = ascii_fold(consensus_name)
            if (
                primary_fold != cons_fold
                and primary_fold not in cons_fold
                and cons_fold not in primary_fold
                and len(q1_answer.split()) >= 5
            ):
                audit_reasons.append("Q1_DIFFERS_FROM_FOLDER_MAJORITY")

        return links, audit_reasons

    def build_catalog(
        self,
        entity_asset_counts: dict[str, int],
        entity_occurrence_counts: dict[str, int],
    ) -> list[dict[str, Any]]:
        """Xuat danh muc thuc the chuan hoa voi entity_type theo tan suat category cao nhat."""
        rows: list[dict[str, Any]] = []
        for eid, cname in self._names.items():
            cat_counter = self._category_counts.get(eid) or Counter()
            ordered_cats = [c for c, _ in cat_counter.most_common()]
            main_cat = ordered_cats[0] if ordered_cats else ""
            kb_info = self._kb_by_fold.get(ascii_fold(cname), {})
            aliases = sorted(a for a in self._aliases.get(eid, set()) if a != cname)
            rows.append(
                {
                    "entity_id": eid,
                    "canonical_name": cname,
                    "entity_type": CATEGORY_ENTITY_TYPES.get(main_cat, "cultural_entity"),
                    "primary_category": main_cat,
                    "categories": ordered_cats,
                    "aliases": aliases[:25],
                    "kb_description": kb_info.get("description") or None,
                    "kb_cultural_significance": kb_info.get("cultural_significance") or None,
                    "unique_asset_count": entity_asset_counts.get(eid, 0),
                    "occurrence_count": entity_occurrence_counts.get(eid, 0),
                    "status": "CANONICAL_CANDIDATE",
                }
            )
        rows.sort(key=lambda r: (-r["unique_asset_count"], r["canonical_name"]))
        return rows
