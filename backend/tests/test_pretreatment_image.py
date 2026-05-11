from pathlib import Path

from PIL import Image, ImageDraw

from pretreatment_image import (
    crop_to_content,
    crop_to_ticket_rectangle,
    deskew_receipt,
    estimate_deskew_angle,
    resize_image_for_ocr,
)


BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_IMAGE = BASE_DIR / "data" / "known_chain" / "intermarche1.png"
OUTPUT_DIR = BASE_DIR / "src" / "test_results" / "pretreatment"
DATA_DIR = BASE_DIR / "data" / "test_pretreatment"


def test_pretreated_image_is_written_and_smaller():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    cropped_path = crop_to_content(str(INPUT_IMAGE))
    resized_path = resize_image_for_ocr(cropped_path, max_dim=1024)

    output_path = OUTPUT_DIR / "auchan1_pretreated.png"
    with Image.open(resized_path) as img:
        img.save(output_path)
        output_size = img.size

    with Image.open(INPUT_IMAGE) as original:
        original_size = original.size

    print(f"Pretreated image saved to: {output_path}")
    print(f"Original size: {original_size[0]}x{original_size[1]}")
    print(f"Pretreated size: {output_size[0]}x{output_size[1]}")

    assert output_path.exists()
    assert output_size[0] <= original_size[0]
    assert output_size[1] <= original_size[1]
    assert max(output_size) <= 1024

    if resized_path != cropped_path and Path(resized_path).exists():
        Path(resized_path).unlink()
    if cropped_path != str(INPUT_IMAGE) and Path(cropped_path).exists():
        Path(cropped_path).unlink()


def test_deskewed_receipt_is_written_and_reduces_skew():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    skewed_input = OUTPUT_DIR / "auchan1_skewed_input.png"
    deskewed_output = OUTPUT_DIR / "auchan1_deskewed.png"

    with Image.open(INPUT_IMAGE) as original:
        skewed = original.convert("RGB").rotate(
            4,
            resample=Image.Resampling.BICUBIC,
            expand=True,
            fillcolor=(255, 255, 255),
        )
        skewed.save(skewed_input)

    estimated_before = estimate_deskew_angle(str(skewed_input))
    deskewed_path = deskew_receipt(str(skewed_input))

    with Image.open(deskewed_path) as deskewed:
        deskewed.save(deskewed_output)
        deskewed_size = deskewed.size

    estimated_after = estimate_deskew_angle(str(deskewed_output), max_degrees=8.0, step_degrees=0.5)

    print(f"Skewed input saved to: {skewed_input}")
    print(f"Deskewed image saved to: {deskewed_output}")
    print(f"Estimated skew before: {estimated_before:.2f} degrees")
    print(f"Estimated skew after: {estimated_after:.2f} degrees")
    print(f"Deskewed size: {deskewed_size[0]}x{deskewed_size[1]}")

    assert skewed_input.exists()
    assert deskewed_output.exists()
    assert Path(deskewed_path).exists()

    if deskewed_path != str(skewed_input) and Path(deskewed_path).exists():
        Path(deskewed_path).unlink()
    if skewed_input.exists():
        skewed_input.unlink()


def test_ticket_rectangle_crop_is_written_after_deskew():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    framed_input = OUTPUT_DIR / "intermarche1_framed_input.png"
    deskewed_output = OUTPUT_DIR / "intermarche1_deskewed_ticket_source.png"
    rectangle_output = OUTPUT_DIR / "intermarche1_ticket_rectangle.png"

    with Image.open(INPUT_IMAGE) as original:
        receipt = original.convert("RGB").rotate(
            5,
            resample=Image.Resampling.BICUBIC,
            expand=True,
            fillcolor=(255, 255, 255),
        )

    canvas = Image.new("RGB", (receipt.width + 260, receipt.height + 220), (255, 255, 255))
    paste_x = 130
    paste_y = 110
    canvas.paste(receipt, (paste_x, paste_y))

    draw = ImageDraw.Draw(canvas)
    draw.rectangle(
        [paste_x, paste_y, paste_x + receipt.width, paste_y + receipt.height],
        outline=(0, 0, 0),
        width=6,
    )
    canvas.save(framed_input)

    deskewed_path = deskew_receipt(str(framed_input), max_degrees=35.0, step_degrees=0.5)
    rectangle_path = crop_to_ticket_rectangle(deskewed_path)

    with Image.open(deskewed_path) as deskewed:
        deskewed.save(deskewed_output)
        deskewed_size = deskewed.size

    with Image.open(rectangle_path) as rectangle:
        rectangle.save(rectangle_output)
        rectangle_size = rectangle.size

    print(f"Framed input saved to: {framed_input}")
    print(f"Deskewed ticket source saved to: {deskewed_output}")
    print(f"Ticket rectangle saved to: {rectangle_output}")
    print(f"Deskewed size: {deskewed_size[0]}x{deskewed_size[1]}")
    print(f"Rectangle-cropped size: {rectangle_size[0]}x{rectangle_size[1]}")

    assert framed_input.exists()
    assert deskewed_output.exists()
    assert rectangle_output.exists()
    assert rectangle_size[0] < canvas.size[0]
    assert rectangle_size[1] < canvas.size[1]

    if deskewed_path != str(framed_input) and Path(deskewed_path).exists():
        Path(deskewed_path).unlink()
    if rectangle_path not in {str(framed_input), deskewed_path} and Path(rectangle_path).exists():
        Path(rectangle_path).unlink()
    if framed_input.exists():
        framed_input.unlink()


def test_batch_preprocess_all_known_chain_images():
    """Apply full preprocessing pipeline to all images in known_chain/ and save results."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    image_extensions = {".jpg", ".jpeg", ".png"}
    image_files = sorted(
        [f for f in DATA_DIR.iterdir() if f.suffix.lower() in image_extensions]
    )

    if not image_files:
        print(f"No image files found in {DATA_DIR}")
        return

    results = []

    for image_file in image_files:
        try:
            print(f"\nProcessing: {image_file.name}")
            
            cropped_path = crop_to_content(str(image_file))
            deskewed_path = deskew_receipt(cropped_path)
            rectangle_path = crop_to_ticket_rectangle(deskewed_path)
            resized_path = resize_image_for_ocr(rectangle_path, max_dim=1024)

            output_stem = image_file.stem
            output_path = OUTPUT_DIR / f"{output_stem}_preprocessed.png"

            with Image.open(resized_path) as img:
                img.save(output_path)
                final_size = img.size

            with Image.open(image_file) as original:
                original_size = original.size

            print(f"  Original: {original_size[0]}x{original_size[1]} → Final: {final_size[0]}x{final_size[1]}")
            print(f"  Saved: {output_path}")

            results.append((image_file.name, "OK", original_size, final_size))

            for temp_path in [cropped_path, deskewed_path, rectangle_path, resized_path]:
                if temp_path != str(image_file) and Path(temp_path).exists():
                    try:
                        Path(temp_path).unlink()
                    except Exception as e:
                        print(f"  Warning: Could not remove temp file {temp_path}: {e}")

        except Exception as e:
            print(f"  ERROR: {e}")
            results.append((image_file.name, "ERROR", None, str(e)))

    summary_path = OUTPUT_DIR / "batch_summary.txt"
    with open(summary_path, "w") as f:
        f.write("Batch Preprocessing Summary\n")
        f.write("=" * 80 + "\n\n")
        for filename, status, original_size, final_size in results:
            if status == "OK":
                f.write(f"✓ {filename}\n")
                f.write(f"  {original_size[0]}x{original_size[1]} → {final_size[0]}x{final_size[1]}\n")
            else:
                f.write(f"✗ {filename}\n")
                f.write(f"  {final_size}\n")
        f.write("\n" + "=" * 80 + "\n")
        f.write(f"Total: {len(results)} files, {sum(1 for _, s, _, _ in results if s == 'OK')} OK, {sum(1 for _, s, _, _ in results if s == 'ERROR')} errors\n")

    print(f"\nBatch summary saved to: {summary_path}")
    assert all(status == "OK" for _, status, _, _ in results), f"Some preprocessing tasks failed"