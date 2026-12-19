import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AKAR))

HEADER = "id_kunjungan,id_peserta,lokasi,layanan,mulai,selesai,zona,biaya,diperbarui_pada,catatan\n"


def csv_dari(*baris: str) -> str:
    """Bantu tulis CSV kecil: tiap argumen satu baris tanpa header."""
    return HEADER + "".join(b + "\n" for b in baris)
