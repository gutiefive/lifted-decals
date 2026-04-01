import { useState, useCallback, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Layers, Github, RotateCcw } from "lucide-react";
import DropZone from "./components/DropZone";
import ProgressStepper from "./components/ProgressStepper";
import DownloadSection from "./components/DownloadButton";
import ProductSelector from "./components/ProductSelector";
import ProductConfig from "./components/ProductConfig";

export default function App() {
  const [step, setStep] = useState(null);
  const [jobId, setJobId] = useState(null);
  const [error, setError] = useState(null);
  const [done, setDone] = useState(false);
  const [previewSrc, setPreviewSrc] = useState(null);

  const [allProducts, setAllProducts] = useState(null);
  const [selectedProduct, setSelectedProduct] = useState(null);
  const [productSchema, setProductSchema] = useState(null);
  const [selectingProduct, setSelectingProduct] = useState(false);
  const [configuring, setConfiguring] = useState(false);

  useEffect(() => {
    fetch("/api/product-config")
      .then((r) => {
        if (!r.ok) throw new Error("Failed to load products");
        return r.json();
      })
      .then((data) => {
        if (data && !data.detail && typeof data === "object") {
          setAllProducts(data);
        }
      })
      .catch((err) => console.error("product-config:", err));
  }, []);

  const reset = () => {
    setStep(null);
    setJobId(null);
    setError(null);
    setDone(false);
    setPreviewSrc(null);
    setAllProducts((prev) => prev);
    setSelectedProduct(null);
    setProductSchema(null);
    setSelectingProduct(false);
    setConfiguring(false);
  };

  const safeError = async (res, fallback) => {
    try {
      const body = await res.json();
      return body.detail || fallback;
    } catch {
      return `${fallback} (HTTP ${res.status})`;
    }
  };

  const runPipeline = useCallback(async (file) => {
    setError(null);
    setDone(false);
    setPreviewSrc(null);
    setSelectingProduct(false);
    setConfiguring(false);
    setSelectedProduct(null);
    setProductSchema(null);

    try {
      setStep("upload");
      const form = new FormData();
      form.append("file", file);
      const uploadRes = await fetch("/api/upload", { method: "POST", body: form });
      if (!uploadRes.ok) throw new Error(await safeError(uploadRes, "Upload failed"));
      const { job_id } = await uploadRes.json();
      setJobId(job_id);

      setStep("remove_bg");
      const bgRes = await fetch(`/api/remove-bg/${job_id}`, { method: "POST" });
      if (!bgRes.ok) throw new Error(await safeError(bgRes, "Background removal failed"));
      setPreviewSrc(`/api/files/${job_id}/transparent.png`);

      setStep("vectorize");
      const vecRes = await fetch(`/api/vectorize/${job_id}`, { method: "POST" });
      if (!vecRes.ok) throw new Error(await safeError(vecRes, "Vectorization failed"));

      setStep("select_product");
      setSelectingProduct(true);
    } catch (err) {
      console.error(err);
      setError(err.message);
    }
  }, []);

  const handleProductSelect = useCallback((productKey) => {
    setSelectedProduct(productKey);
    setSelectingProduct(false);
    if (allProducts && allProducts[productKey]) {
      setProductSchema(allProducts[productKey].config);
    }
    setStep("configure");
    setConfiguring(true);
  }, [allProducts]);

  const handleGenerate = useCallback(
    async (config) => {
      setConfiguring(false);
      setError(null);

      try {
        setStep("generate");
        const stlRes = await fetch(`/api/generate-stl/${jobId}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ ...config, product: selectedProduct }),
        });
        if (!stlRes.ok) throw new Error(await safeError(stlRes, "Generation failed"));
        setDone(true);
      } catch (err) {
        console.error(err);
        setError(err.message);
      }
    },
    [jobId, selectedProduct]
  );

  const processing = step !== null && !done && !error && !selectingProduct && !configuring;

  return (
    <div className="min-h-screen flex flex-col">
      <header className="w-full border-b border-white/5">
        <div className="max-w-4xl mx-auto flex items-center justify-between px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-bambu/10 border border-bambu/30 flex items-center justify-center">
              <Layers className="text-bambu" size={18} />
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight">
                Lifted<span className="text-bambu">Decals</span>
              </h1>
              <p className="text-[10px] text-white/30 font-mono uppercase tracking-wider -mt-0.5">
                Upload &rarr; Pick &rarr; Print
              </p>
            </div>
          </div>
          <a
            href="https://github.com/gutiefive/lifted-decals"
            target="_blank"
            rel="noopener noreferrer"
            className="text-white/20 hover:text-white/50 transition-colors"
          >
            <Github size={20} />
          </a>
        </div>
      </header>

      <main className="flex-1 flex items-start justify-center px-4 py-12">
        <div className="w-full max-w-xl flex flex-col gap-8">
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            className="text-center"
          >
            <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight">
              Upload a logo. Pick a product.
              <br />
              <span className="text-bambu text-glow">Print in 3D.</span>
            </h2>
            <p className="text-white/35 mt-3 text-sm max-w-md mx-auto leading-relaxed">
              Drop a PNG or JPG. Choose from helmet decals, bat knobs, keychains, and more.
              Get a 3D-printable STL and multi-color 3MF for Bambu Lab.
            </p>
          </motion.div>

          <DropZone onFile={runPipeline} disabled={processing || selectingProduct || configuring} />

          <AnimatePresence>
            {step && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                exit={{ opacity: 0, height: 0 }}
                className="overflow-hidden"
              >
                <div className="glass rounded-2xl p-6">
                  <ProgressStepper
                    activeStep={done ? "complete" : step}
                    error={error}
                  />

                  <AnimatePresence>
                    {previewSrc && (
                      <motion.div
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        className="mt-5 flex justify-center"
                      >
                        <div className="relative">
                          <div
                            className="absolute inset-0 rounded-lg"
                            style={{
                              background:
                                "repeating-conic-gradient(#1a1a1a 0% 25%, #242424 0% 50%) 0 0 / 16px 16px",
                            }}
                          />
                          <img
                            src={previewSrc}
                            alt="Transparent preview"
                            className="relative max-h-36 rounded-lg border border-white/10"
                          />
                        </div>
                      </motion.div>
                    )}
                  </AnimatePresence>

                  {error && (
                    <motion.p
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      className="mt-4 text-red-400 text-sm text-center font-mono"
                    >
                      {error}
                    </motion.p>
                  )}
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          <AnimatePresence>
            {selectingProduct && allProducts && (
              <ProductSelector
                products={allProducts}
                onSelect={handleProductSelect}
              />
            )}
          </AnimatePresence>

          <AnimatePresence mode="wait">
            {configuring && productSchema && (
              <motion.div
                key={`config-${selectedProduct}`}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
              >
                <ProductConfig
                  key={selectedProduct}
                  productKey={selectedProduct}
                  config={productSchema}
                  onGenerate={handleGenerate}
                />
              </motion.div>
            )}
          </AnimatePresence>

          <AnimatePresence>
            {done && (
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0 }}
              >
                <DownloadSection jobId={jobId} />
              </motion.div>
            )}
          </AnimatePresence>

          {(done || error) && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="flex justify-center"
            >
              <button
                onClick={reset}
                className="flex items-center gap-2 text-white/30 hover:text-white/60
                           text-sm transition-colors font-medium"
              >
                <RotateCcw size={14} />
                Start over
              </button>
            </motion.div>
          )}
        </div>
      </main>

      <footer className="border-t border-white/5 py-5">
        <p className="text-center text-white/15 text-xs font-mono">
          Lifted Decals &bull; rembg + scikit-image + numpy-stl &bull; Built for Bambu Lab
        </p>
      </footer>
    </div>
  );
}
