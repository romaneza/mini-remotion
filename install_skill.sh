#!/usr/bin/env bash
# Pasang / segarkan skill "mini-remotion" ke semua tool AI di mesin ini.
#
#   ./install_skill.sh          # SALIN SKILL.md ke tiap tool (paling kompatibel)
#   ./install_skill.sh link     # SYMLINK ke SKILL.md proyek (auto-update, semua tool)
#   ./install_skill.sh --help
#
# SKILL.md di folder proyek = satu-satunya sumber. Setelah mengubahnya, jalankan
# ulang skrip ini supaya semua tool ikut dapat versi terbaru.
set -euo pipefail

PROJ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$PROJ/SKILL.md"
SNAME="mini-remotion"

# ── Tool tujuan ────────────────────────────────────────────────────────────
# Menerima SALINAN file:
COPY_BASES=(
  "$HOME/.claude/skills"            # Claude Code
  "$HOME/.codex/skills"             # Codex CLI
  "$HOME/.gemini/skills"            # Gemini CLI
  "$HOME/.config/opencode/skills"   # opencode
)
# Menerima SYMLINK ke SKILL.md proyek:
LINK_BASES=(
  "$HOME/.zcode/skills"             # ZCode
)
# Sisa instalasi lama yang sudah tidak dipakai tool (dibersihkan):
STALE=(
  "$HOME/.gemini/config/skills/$SNAME"
)

usage() {
  sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'
  exit 0
}

MODE="copy"
case "${1:-}" in
  ""|copy) MODE="copy" ;;
  link)    MODE="link" ;;
  -h|--help) usage ;;
  *) echo "Mode tidak dikenal: $1 (pakai 'copy' atau 'link')"; exit 1 ;;
esac

[ -f "$SRC" ] || { echo "GAGAL: $SRC tidak ditemukan."; exit 1; }

SRC_MD5="$(md5 -q "$SRC")"
SRC_BYTES="$(wc -c < "$SRC" | tr -d ' ')"
echo "Sumber : ${SRC/#$HOME/~}"
echo "Ukuran : ${SRC_BYTES} byte   md5: ${SRC_MD5}"
echo "Mode   : $MODE"
echo

install_copy() {
  local base="$1"
  if [ ! -d "$base" ]; then
    printf "  lewat    %-56s (folder tidak ada)\n" "${base/#$HOME/~}"
    return
  fi
  local dir="$base/$SNAME"
  mkdir -p "$dir"
  rm -f "$dir/SKILL.md"
  cp -f "$SRC" "$dir/SKILL.md"
  printf "  salin    %-56s\n" "${dir/#$HOME/~}/SKILL.md"
}

install_link() {
  local base="$1"
  if [ ! -d "$base" ]; then
    printf "  lewat    %-56s (folder tidak ada)\n" "${base/#$HOME/~}"
    return
  fi
  local dir="$base/$SNAME"
  mkdir -p "$dir"
  rm -f "$dir/SKILL.md"
  ln -s "$SRC" "$dir/SKILL.md"
  printf "  symlink  %-56s\n" "${dir/#$HOME/~}/SKILL.md"
}

if [ "$MODE" = "link" ]; then
  for b in "${LINK_BASES[@]}" "${COPY_BASES[@]}"; do install_link "$b"; done
else
  for b in "${COPY_BASES[@]}"; do install_copy "$b"; done
  for b in "${LINK_BASES[@]}"; do install_link "$b"; done
fi

# Bersihkan sisa instalasi lama
for d in "${STALE[@]}"; do
  if [ -e "$d" ]; then
    rm -rf "$d"
    printf "  bersih   %-56s (sisa lama)\n" "${d/#$HOME/~}"
  fi
done

# ── Verifikasi ─────────────────────────────────────────────────────────────
echo
echo "Verifikasi:"
ok=0
fail=0

check_target() {
  local base="$1"
  local f="$base/$SNAME/SKILL.md"
  [ -d "$base" ] || return 0
  local kind="salin"
  [ -L "$f" ] && kind="symlink"
  # md5 -q mengikuti symlink, jadi pemeriksaan ini berlaku untuk kedua bentuk
  if [ -e "$f" ] && [ "$(md5 -q "$f")" = "$SRC_MD5" ]; then
    printf "  OK       %-56s (%s)\n" "${f/#$HOME/~}" "$kind"
    ok=$((ok + 1))
  else
    printf "  BEDA     %-56s\n" "${f/#$HOME/~}"
    fail=$((fail + 1))
  fi
}

if [ "$MODE" = "link" ]; then
  for b in "${LINK_BASES[@]}" "${COPY_BASES[@]}"; do check_target "$b"; done
else
  for b in "${COPY_BASES[@]}" "${LINK_BASES[@]}"; do check_target "$b"; done
fi

echo
echo "Selesai: $ok lokasi siap, $fail bermasalah."
[ "$fail" -eq 0 ]
