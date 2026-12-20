#!/bin/bash
# Запечатать файлы перед выгрузкой артефактом открытого стенда (правило: телеметрия и вывод движков наружу не уходят).
# Для каждого файла: случайный ключ → AES-256-CBC (pbkdf2) → F.enc; ключ шифруется открытым ключом Инфраструктуры → F.key.enc; F удаляется.
# Вскрыть может только Инфраструктура (закрытый ключ вне репозитория):
#   openssl pkeyutl -decrypt -inkey priv.pem -in F.key.enc -out k; openssl enc -d -aes-256-cbc -pbkdf2 -pass file:k -in F.enc -out F
set -u
PUB="$(dirname "$0")/infra_pub.pem"
for f in "$@"; do
  [ -f "$f" ] || continue
  k=$(mktemp); openssl rand -hex 32 > "$k"
  openssl enc -aes-256-cbc -pbkdf2 -salt -pass file:"$k" -in "$f" -out "$f.enc" && \
  openssl pkeyutl -encrypt -pubin -inkey "$PUB" -in "$k" -out "$f.key.enc" && rm -f "$f"
  rm -f "$k"
done
