# BgRemover

Run "Start BgRemover.cmd" to open the website. Keep the console open while using it.

Choose Upload image, select one JPG, PNG or WebP up to 20 MB, then select Remove background. Download the transparent PNG when processing finishes.

Images are processed locally using ONNX Runtime and the BiRefNet-General-Lite model. The first removal loads the model into memory and can take longer. CPU processing time depends on the computer.

To recreate the environment, install uv and run setup.ps1 from PowerShell. Setup downloads Python dependencies and the model if missing. The model comes from the rembg release of BiRefNet-General-Lite.

The server listens on 127.0.0.1:8000. This setup is intended for local use.

## Edge settings

Choose Sharp, Natural or Soft, or adjust Edge softness and Edge size directly. Refine edges aligns the mask with image detail. Reduce color halos estimates nearby background colors to clean up partially transparent edges. Select Update result after changing settings. The model mask is cached while the server is running, so repeated adjustments are faster.

Restart BgRemover after updating the project to load the new processing code. Run edge tests with .venv\Scripts\python.exe -m unittest discover -s tests.

## GitHub Pages browser version

The static site is generated in docs/ by running python build_pages.py from the project folder. It downloads the model in 8 MiB parts and runs inference using ONNX Runtime Web. The first visit downloads about 224 MB plus the runtime. Images are processed on the visitor's device.

To publish, create a public GitHub repository, commit the source and docs/ folder, then select Settings > Pages > Deploy from a branch > main > /docs. Do not commit .venv or the original models/ directory. The generated docs/model files contain the model weights.

Browser mode currently supports softness adjustment. The local Python version also supports edge size, guided refinement and color cleanup. Browser inference still needs end-to-end testing on target devices. Verify the model's redistribution license before publishing the weights.
