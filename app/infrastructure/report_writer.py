def render_text_table(title: str, rows: list[dict]) -> str:
    lines: list[str] = []
    lines.append("=" * 80)
    lines.append(title.upper())
    lines.append("=" * 80)

    if not rows:
        lines.append("")
        lines.append("Keine Daten vorhanden.")
        return "\n".join(lines)

    columns = list(rows[0].keys())
    widths = {column: len(column) for column in columns}

    for row in rows:
        for column in columns:
            widths[column] = max(widths[column], len(str(row.get(column, ""))))

    header = "  ".join(f"{column:<{widths[column]}}" for column in columns)
    separator = "  ".join("-" * widths[column] for column in columns)

    lines.append("")
    lines.append(header)
    lines.append(separator)

    for row in rows:
        lines.append("  ".join(f"{str(row.get(column, '')):<{widths[column]}}" for column in columns))

    return "\n".join(lines)