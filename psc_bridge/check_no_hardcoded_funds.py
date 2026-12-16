# -*- coding: utf-8 -*-
"""
部署前防再發檢查：掃描 frontend/src/ 是否殘留寫死的個人資金、持股股數、目標股數或過期下單文案。
用法：python psc_bridge/check_no_hardcoded_funds.py
若有違規，輸出明細並以非 0 狀態碼中止部署。
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, "frontend", "src")

FORBIDDEN_PATTERNS = [
    (r"待週一", "殘留過期補單文案（待週一）"),
    (r"待補單", "殘留過期補單文案（待補單）"),
    (r"240\s*股", "寫死舊 SGOV 目標股數（240 股）"),
    (r"260\s*股", "寫死 SGOV 持股數（260 股，應改讀 ledger_positions）"),
    (r"27,100", "寫死舊美元現金（27,100）"),
    (r"926\.94", "寫死美元現金餘額（926.94，應改讀 ledger_positions）"),
    (r"100\.565", "寫死 SGOV 成交價（應改讀 ledger_positions）"),
    (r"100\.67", "寫死 SGOV 均價（應改讀 ledger_positions）"),
    (r"7\s*張", "寫死 00406A 張數（7 張，應改讀 ledger_positions）"),
    (r"張\s*00632R", "前端殘留永久禁買標的 00632R 建議或持倉文案"),
]


def main():
    violations = []
    for dp, _, fns in os.walk(SRC_DIR):
        for fn in sorted(fns):
            if not fn.endswith((".jsx", ".js")):
                continue
            fp = os.path.join(dp, fn)
            rel = os.path.relpath(fp, ROOT)
            with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                for i, line in enumerate(f, 1):
                    # 跳過純註解行
                    s = line.strip()
                    if s.startswith("//") or s.startswith("/*") or s.startswith("*"):
                        continue
                    for pat, desc in FORBIDDEN_PATTERNS:
                        if re.search(pat, line):
                            violations.append((rel, i, desc, s[:100]))
    if violations:
        print(f"[BLOCKED] 偵測到 {len(violations)} 處前端寫死資金/禁買標的違規，禁止部署：")
        for rel, ln, desc, snippet in violations:
            print(f"  - {rel}:L{ln} | {desc} | {snippet}")
        sys.exit(1)
    print("[PASS] 前端零寫死資金數據檢查通過（0 違規）！")
    sys.exit(0)


if __name__ == "__main__":
    main()
