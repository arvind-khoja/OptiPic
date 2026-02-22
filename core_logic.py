import os
import piexif
from PIL import Image
import pillow_heif

# Register HEIF opener with Pillow so it can read HEIC/HEIF files
# It natively hooks into Pillow so Image.open and Image.save will recognize 'HEIC'
pillow_heif.register_heif_opener()

def process_image(input_path, output_path, output_format, quality, resize_mode="None", resize_value=100, keep_metadata=True):
    """
    Reads an image (JPG, PNG, HEIC), resizes it, compresses it, and saves it
    while attempting to retain important metadata (EXIF/ICC Profile).
    """
    try:
        # 1. Open the image
        img = Image.open(input_path)
        
        # 2. Extract metadata
        exif_dict = None
        icc_profile = None
        
        if keep_metadata:
            # Get EXIF data if present
            if 'exif' in img.info:
                try:
                    exif_dict = piexif.load(img.info['exif'])
                    # We do not modify the EXIF data, just pass it through
                except Exception as e:
                    print(f"Warning: Could not read EXIF data correctly: {e}")

            # Get ICC Profile if present (important for HDR/Color space)
            icc_profile = img.info.get('icc_profile')
        
        # Determine the correct save format for Pillow
        output_format_upper = output_format.upper()
        if output_format_upper == "SAME" or output_format_upper == "SAME AS SOURCE":
            # Extract from the original image (e.g. 'JPEG', 'PNG', 'HEIC')
            # Fallback to JPEG if it can't figure it out
            original_format_ext = os.path.splitext(input_path)[1].upper().replace(".", "")
            if original_format_ext == 'JPG':
                 save_format = 'JPEG'
            elif original_format_ext == 'HEIF':
                 save_format = 'HEIC'
            else:
                 save_format = original_format_ext
        else:
            save_format = output_format_upper
            
        if save_format == 'JPG':
            save_format = 'JPEG'
            
        # JPEG does not support RGBA (transparency), convert to RGB if needed
        if save_format == 'JPEG' and (img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info)):
            # Create a white background image
            background = Image.new('RGB', img.size, (255, 255, 255))
            # Paste the image on the background. 
            if img.mode == 'RGBA':
                background.paste(img, mask=img.split()[3]) # 3 is the alpha channel
            else:
                background.paste(img)
            img = background
            
        # Ensure correct output extension in the path if needed
        # (the caller might be relying on this function to return the final path)
        final_ext = save_format.lower()
        if final_ext == 'jpeg': final_ext = 'jpg'
        
        # If the requested output path explicitly contradicts our logic, ideally the GUI handler manages the path. 
        # But we ensure save_format is correct.

        # --- RESIZE LOGIC ---
        if resize_mode != "None":
            original_width, original_height = img.size
            new_width, new_height = original_width, original_height
            
            if resize_mode == "Percentage (%)":
                scale = resize_value / 100.0
                new_width = int(original_width * scale)
                new_height = int(original_height * scale)
            elif resize_mode == "Width (px)":
                if resize_value != original_width and resize_value > 0:
                    scale = resize_value / float(original_width)
                    new_width = int(original_width * scale)
                    new_height = int(original_height * scale)
            
            if (new_width, new_height) != (original_width, original_height) and new_width > 0 and new_height > 0:
                # Use LANCZOS for high-quality downsampling
                img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        # --------------------

    except Exception as e:
        return False, f"Read/Resize error: {e}", 0, 0

    # 3. Save the image with new quality and metadata
    save_kwargs = {
        'format': save_format,
        'optimize': True
    }
    
    # Only apply 'quality' to formats that support it (JPEG, WEBP, HEIC etc.)
    # PNG uses 'compress_level' (0-9) instead of 'quality' (1-100)
    if save_format == 'PNG':
        # Map 1-100 quality to 9-0 compress_level (higher quality = lower compression)
        # Note: PNG compression is lossless, so this just affects file size vs compute time, not visual quality.
        # But for user simplicity, we keep the slider.
        compress_level = max(0, min(9, int((100 - quality) / 10)))
        save_kwargs['compress_level'] = compress_level
    elif save_format == 'HEIC':
        # PIL/pillow-heif registers the save handler under 'HEIF' even for .heic extensions
        save_kwargs['format'] = 'HEIF'
        save_kwargs['quality'] = quality
    else:
        save_kwargs['quality'] = quality
    
    # Re-attach ICC Profile
    if icc_profile:
        save_kwargs['icc_profile'] = icc_profile
        
    # Re-attach EXIF data (only for JPEG and HEIC usually)
    if exif_dict and save_format in ('JPEG', 'HEIC'):
        try:
            exif_bytes = piexif.dump(exif_dict)
            save_kwargs['exif'] = exif_bytes
        except Exception as e:
            print(f"Warning: Could not save EXIF data: {e}")
            
    try:        
        # Save!
        img.save(output_path, **save_kwargs)
        
        # verify the file was created
        if os.path.exists(output_path):
             orig_size = os.path.getsize(input_path)
             new_size = os.path.getsize(output_path)
             return True, f"Successfully saved to {output_path}", orig_size, new_size
        else:
             return False, "Save completed but file not found.", 0, 0

    except Exception as e:
        return False, f"Save error: {e}", 0, 0
