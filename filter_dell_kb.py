import json
import argparse
import sys
import os


def filter_by_affected_products(input_file, search_string):
    """
    JSONファイルからAffected ProductsのValueに指定文字列が含まれる
    エントリを抽出し、新しいファイルに書き出す。

    Args:
        input_file (str): 読み込むJSONファイル名。
        search_string (str): Affected Productsの値に含まれるか検索する文字列。
    """
    # 出力ファイル名を生成: 入力ファイル名（拡張子なし）+ 検索文字列 + .txt
    base_name = os.path.splitext(input_file)[0]
    output_file = f"{base_name}_{search_string}.txt"

    print(f"Input file : {input_file}")
    print(f"Search string : {search_string}")
    print(f"Output file : {output_file}")

    try:
        with open(input_file, "r", encoding="utf-8") as f:
            articles = json.load(f)
    except FileNotFoundError:
        print(f"Error: File '{input_file}' not found.", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Error: Failed to parse JSON file. {e}", file=sys.stderr)
        sys.exit(1)

    if not isinstance(articles, list):
        print("Error: JSON file must contain a top-level array.", file=sys.stderr)
        sys.exit(1)

    matched_count = 0

    with open(output_file, "w", encoding="utf-8") as out_f:
        out_f.write('[\n')
        first_entry = True

        for article in articles:
            affected_products = article.get("Affected Products", "")

            # Affected Productsが文字列の場合と、リストの場合の両方に対応
            if isinstance(affected_products, list):
                combined = "\n".join(affected_products)
            else:
                combined = affected_products

            # 大文字・小文字を区別せずに検索
            if search_string.lower() in combined.lower():
                if not first_entry:
                    out_f.write(',\n')
                json.dump(article, out_f, ensure_ascii=False, indent=4)
                first_entry = False
                matched_count += 1

        out_f.write('\n]')

    print(f"\nDone. {matched_count} article(s) matched and saved to '{output_file}'.")


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Filter Dell KB JSON file by Affected Products field. "
            "Outputs matching entries to a new file."
        )
    )
    parser.add_argument(
        "input_file",
        type=str,
        help="Path to the input JSON file created by the scraper."
    )
    parser.add_argument(
        "search_string",
        type=str,
        help="String to search for in the Affected Products field."
    )

    args = parser.parse_args()

    filter_by_affected_products(args.input_file, args.search_string)


if __name__ == "__main__":
    main()