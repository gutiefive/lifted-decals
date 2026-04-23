import { useState } from "react";
import { motion } from "framer-motion";
import { HardHat } from "lucide-react";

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
  { value: "1.0", label: "1.0 mm (flush)" },
  { value: "1.5", label: "1.5 mm (raised)" },
  { value: "2.0", label: "2.0 mm (bold)" },
];

export default function HelmetConfig({ onGenerate }) {
  const [targetSize, setTargetSize] = useState("85");
  const [baseThickness, setBaseThickness] = useState("1.2");
  const [logoHeight, setLogoHeight] = useState("1.5");

  const handleGenerate = () => {
    onGenerate({
      target_size: targetSize,
      base_thickness: baseThickness,
      logo_height: logoHeight,
    });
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

      <motion.button
        whileHover={{ scale: 1.02 }}
        whileTap={{ scale: 0.98 }}
        onClick={handleGenerate}
        className="w-full mt-4 py-3 rounded-xl bg-bambu text-carbon-900 font-bold text-sm
                   shadow-glow hover:shadow-glow transition-all duration-200"
      >
        Generate Helmet Decal
      </motion.button>
    </div>
  );
}
