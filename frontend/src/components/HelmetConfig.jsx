import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { HardHat, Hash } from "lucide-react";

function OptionCard({ selected, onClick, children }) {
  return (
    <motion.button
      whileHover={{ scale: 1.03 }}
      whileTap={{ scale: 0.97 }}
      onClick={onClick}
      className={`
        px-4 py-3 rounded-xl text-sm font-medium transition-all duration-200
        ${selected
          ? "bg-bambu/15 border-bambu/50 text-bambu border-2"
          : "glass border border-white/10 text-white/60 hover:text-white/80 hover:border-white/20"
        }
      `}
    >
      {children}
    </motion.button>
  );
}

function Section({ label, children }) {
  return (
    <div className="space-y-2">
      <label className="text-xs font-mono uppercase tracking-wider text-white/30">
        {label}
      </label>
      <div className="flex flex-wrap gap-2">{children}</div>
    </div>
  );
}

function ColorOption({ color, selected, onClick }) {
  return (
    <motion.button
      whileHover={{ scale: 1.06 }}
      whileTap={{ scale: 0.96 }}
      onClick={onClick}
      className={`
        flex items-center gap-2 px-3 py-2 rounded-xl text-xs font-mono
        transition-all duration-200
        ${selected
          ? "bg-bambu/15 border-bambu/50 text-bambu border-2"
          : "glass border border-white/10 text-white/60 hover:text-white/80 hover:border-white/20"
        }
      `}
    >
      <span
        className="w-6 h-6 rounded-lg border border-white/20"
        style={{ backgroundColor: color }}
      />
      {color.toUpperCase()}
    </motion.button>
  );
}

const SIZES = [
  { value: "70", label: "Small (70 mm)" },
  { value: "85", label: "Medium (85 mm)" },
  { value: "100", label: "Large (100 mm)" },
];

const THICKNESSES = [
  { value: "0.8", label: "0.8 mm (thin)" },
  { value: "1.2", label: "1.2 mm (standard)" },
  { value: "1.5", label: "1.5 mm (thick)" },
];

const HEIGHTS = [
  { value: "1.2", label: "1.2 mm (low)" },
  { value: "1.6", label: "1.6 mm (raised)" },
  { value: "2.0", label: "2.0 mm (bold)" },
];

const FONTS = [
  { value: "block", label: "Block" },
  { value: "modern", label: "Modern" },
  { value: "classic", label: "Classic" },
];

const NUMBER_SIZES = [
  { value: "25", label: "Small (25 mm)" },
  { value: "35", label: "Medium (35 mm)" },
  { value: "45", label: "Large (45 mm)" },
];

export default function HelmetConfig({ logoColors = [], onGenerate }) {
  const [targetSize, setTargetSize] = useState("85");
  const [baseThickness, setBaseThickness] = useState("1.2");
  const [logoHeight, setLogoHeight] = useState("1.6");
  const [includeNumber, setIncludeNumber] = useState(false);
  const [number, setNumber] = useState("");
  const [numberFont, setNumberFont] = useState("block");
  const [numberSize, setNumberSize] = useState("35");
  const [numberColor, setNumberColor] = useState("");

  const selectedNumberColor = numberColor || logoColors[0]?.value || "";

  const handleGenerate = () => {
    const config = {
      target_size: targetSize,
      base_thickness: baseThickness,
      logo_height: logoHeight,
    };
    if (includeNumber && number.trim()) {
      config.number = number.trim();
      config.number_font = numberFont;
      config.number_size = numberSize;
      if (selectedNumberColor) {
        config.number_color = selectedNumberColor;
      }
    }
    onGenerate(config);
  };

  return (
    <div className="glass rounded-2xl p-6 space-y-5">
      <div className="flex items-center gap-2 mb-1">
        <HardHat className="text-bambu" size={16} />
        <h3 className="text-sm font-bold text-white/80 uppercase tracking-wider">
          Configure Helmet Decal
        </h3>
      </div>

      <Section label="Decal Size">
        {SIZES.map((opt) => (
          <OptionCard
            key={opt.value}
            selected={targetSize === opt.value}
            onClick={() => setTargetSize(opt.value)}
          >
            {opt.label}
          </OptionCard>
        ))}
      </Section>

      <Section label="Base Thickness">
        {THICKNESSES.map((opt) => (
          <OptionCard
            key={opt.value}
            selected={baseThickness === opt.value}
            onClick={() => setBaseThickness(opt.value)}
          >
            {opt.label}
          </OptionCard>
        ))}
      </Section>

      <Section label="Logo Height">
        {HEIGHTS.map((opt) => (
          <OptionCard
            key={opt.value}
            selected={logoHeight === opt.value}
            onClick={() => setLogoHeight(opt.value)}
          >
            {opt.label}
          </OptionCard>
        ))}
      </Section>

      {/* ── Number Section ── */}
      <div className="border-t border-white/10 pt-4 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Hash className="text-bambu" size={16} />
            <label className="text-xs font-mono uppercase tracking-wider text-white/30">
              Helmet Number
            </label>
          </div>
          <button
            onClick={() => setIncludeNumber(!includeNumber)}
            className={`
              relative w-11 h-6 rounded-full transition-colors duration-200
              ${includeNumber ? "bg-bambu/60" : "bg-white/10"}
            `}
          >
            <span
              className={`
                absolute top-0.5 left-0.5 w-5 h-5 rounded-full bg-white
                transition-transform duration-200 shadow
                ${includeNumber ? "translate-x-5" : "translate-x-0"}
              `}
            />
          </button>
        </div>

        <AnimatePresence>
          {includeNumber && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              className="space-y-4 overflow-hidden"
            >
              <input
                type="text"
                maxLength={4}
                placeholder="e.g. 7, 42, 99"
                value={number}
                onChange={(e) => setNumber(e.target.value)}
                className="w-full px-4 py-3 rounded-xl bg-white/5 border border-white/10
                           text-white placeholder-white/20 text-lg text-center font-bold
                           tracking-widest
                           focus:outline-none focus:border-bambu/50 focus:ring-1 focus:ring-bambu/30
                           transition-all duration-200"
              />

              <Section label="Number Font">
                {FONTS.map((opt) => (
                  <OptionCard
                    key={opt.value}
                    selected={numberFont === opt.value}
                    onClick={() => setNumberFont(opt.value)}
                  >
                    {opt.label}
                  </OptionCard>
                ))}
              </Section>

              <Section label="Number Size">
                {NUMBER_SIZES.map((opt) => (
                  <OptionCard
                    key={opt.value}
                    selected={numberSize === opt.value}
                    onClick={() => setNumberSize(opt.value)}
                  >
                    {opt.label}
                  </OptionCard>
                ))}
              </Section>

              {logoColors.length > 0 && (
                <Section label="Number Color">
                  {logoColors.map((color) => (
                    <ColorOption
                      key={color.value}
                      color={color.value}
                      selected={selectedNumberColor === color.value}
                      onClick={() => setNumberColor(color.value)}
                    />
                  ))}
                </Section>
              )}

              <p className="text-[11px] text-white/20 leading-relaxed">
                Number will be placed beside the logo as a separate piece
                in the same file and use a matching logo color.
              </p>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <motion.button
        whileHover={{ scale: 1.02 }}
        whileTap={{ scale: 0.98 }}
        onClick={handleGenerate}
        className="w-full mt-4 py-3 rounded-xl bg-bambu text-carbon-900 font-bold text-sm
                   shadow-glow hover:shadow-glow transition-all duration-200"
      >
        {includeNumber && number.trim()
          ? `Generate Decal + #${number.trim()}`
          : "Generate Helmet Decal"}
      </motion.button>
    </div>
  );
}
