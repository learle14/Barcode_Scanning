# Barcode Scanning
 
This repository houses code and images to explore how to scan barcodes from images. This will eventually be applied to an AI glasses application.
 
To run please:
1. Run `pip install -r requirements.txt` to install the libraries I used (Python 3.9+). On Linux/Mac you also need ZBar (`sudo apt install libzbar0` or `brew install zbar`), Windows already has it
2. Make sure the slip_pics and slips folders are populated. Run `gen_slips.py` if there are no files in the slips folder
3. Run `python scan_code.py slips --dpi 200` (swap in slip_pics for the photos, and pick whatever dpi you want). Add `--debug` if you want to see where it thinks the barcode is

Expected Results:
 
In my testing all of the PDFs in the slips folder were found.
Only the code in image3.jpeg was found for the slip_pics folder. This is likely because of reflections off of my screen or too steep of viewing angles.
 
It only reads Code 128 barcodes right now, but it can be expanded to decode other barcodes or recognize other information on the slip like SKUs or quantities.