import os
# Set local MONGO_URI before importing modules that use it
os.environ["MONGO_URI"] = "mongodb://localhost:27017/"

import json
import time
from datetime import datetime
import graph_pipeline as Graphpipeline  # renamed from Graphpipeline.py

# Configuration
INPUT_DIR = "/home/arthur/Desktop/resser-quanti/backend/data/known_chain"
OUTPUT_DIR = "/home/arthur/Desktop/resser-quanti/backend/src/test_results"
ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.pdf'}

def format_items_to_table(items):
    if not items:
        return "No items found."
    
    header = "| # | Raw Line | Normalized Name | Brand | Barcode | Source | Qty |\n"
    separator = "|---|---|---|---|---|---|---|\n"
    rows = ""
    for i, it in enumerate(items):
        brand_val = it.brand
        if isinstance(brand_val, list):
            brand_val = ", ".join(brand_val)
        
        rows += f"| {i+1} | {it.raw_line} | {it.normalized_name} | {brand_val or ''} | {it.barcode or ''} | {it.source or ''} | {it.quantity} |\n"
    return header + separator + rows

def run_test_on_image(img_path):
    filename = os.path.basename(img_path)
    print(f"Processing: {filename}")
    
    initial_state = {
        "path": img_path,
        "ocr_text": None,
        "chain": None,
        "items": [],
        "stats": {"start_time": time.time()},
        "error": None,
        "use_llm": True
    }
    
    steps_log = []
    start_time = time.time()
    
    try:
        # Use stream to capture intermediate results at each step
        for step in Graphpipeline.app_graph.stream(initial_state):
            for node_name, state_update in step.items():
                print(f"  - Finished Node: {node_name}")
                # We store a snapshot of what changed in this step
                steps_log.append({
                    "node": node_name,
                    "update": state_update,
                    "timestamp": time.time() - start_time
                })
        
        final_state = steps_log[-1]["update"] if steps_log else initial_state
        return filename, steps_log, None
    except Exception as e:
        print(f"  - Error processing {filename}: {e}")
        return filename, steps_log, str(e)

def generate_markdown_report(filename, steps_log, error):
    report_name = f"{filename}_report.md"
    report_path = os.path.join(OUTPUT_DIR, report_name)
    
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write(f"# Pipeline Test Report: {filename}\n\n")
        f.write(f"**Date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"**File:** `{filename}`\n\n")
        
        if error:
            f.write(f"## ❌ Error\n```\n{error}\n```\n\n")
            
        f.write("## 🔄 Step-by-Step Execution\n\n")
        
        for i, step in enumerate(steps_log):
            node = step["node"]
            f.write(f"### Step {i+1}: Node `{node}`\n")
            f.write(f"Time offset: {step['timestamp']:.2f}s\n\n")
            
            # Show specific interesting parts of the state update
            update = step["update"]
            
            if "ocr_text" in update and update["ocr_text"]:
                f.write("**OCR Output (Snippet):**\n")
                snippet = update["ocr_text"][:500] + ("..." if len(update["ocr_text"]) > 500 else "")
                f.write(f"```text\n{snippet}\n```\n\n")
            
            if "chain" in update:
                f.write(f"**Store Detected:** `{update['chain']}`\n\n")
                
            if "items" in update:
                f.write("**Items State:**\n")
                f.write(format_items_to_table(update["items"]))
                f.write("\n\n")
            
            if "error" in update and update["error"]:
                f.write(f"> [!CAUTION]\n> Node Error: {update['error']}\n\n")

        # Summary of final state if not already covered
        if steps_log:
            last_total_items = []
            # Find last items list
            for s in reversed(steps_log):
                if "items" in s["update"]:
                    last_total_items = s["update"]["items"]
                    break
            
            f.write("## 📝 Final Results Summary\n\n")
            f.write(format_items_to_table(last_total_items))
            f.write("\n\n")

    return report_path

def main():
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)
        print(f"Created output directory: {OUTPUT_DIR}")

    files = [f for f in os.listdir(INPUT_DIR) if os.path.splitext(f)[1].lower() in ALLOWED_EXTENSIONS]
    
    if not files:
        print(f"No valid images found in {INPUT_DIR}")
        return

    print(f"Found {len(files)} files to process.")
    
    summary_report = os.path.join(OUTPUT_DIR, "_batch_summary.md")
    with open(summary_report, 'w') as f:
        f.write("# Batch Pipeline Test - Summary\n\n")
        f.write("| File | Status | Duration | Link |\n")
        f.write("| --- | --- | --- | --- |\n")

        for filename in sorted(files):
            img_path = os.path.join(INPUT_DIR, filename)
            t_start = time.time()
            fname, steps, err = run_test_on_image(img_path)
            duration = time.time() - t_start
            
            report_path = generate_markdown_report(fname, steps, err)
            rel_report = os.path.basename(report_path)
            
            status = "✅ OK" if not err else "❌ FAILED"
            f.write(f"| {filename} | {status} | {duration:.2f}s | [{rel_report}]({rel_report}) |\n")

    print(f"\nDone! Reports generated in {OUTPUT_DIR}")
    print(f"Main summary: {summary_report}")

if __name__ == "__main__":
    main()
