import { motion } from "framer-motion";
import { Layers, KeyRound } from "lucide-react";

const PRODUCT_META = {
  logo_plate: {
    icon: Layers,
    title: "Logo Plate",
    description: "Multi-color flat plate with your logo extruded on top. Silhouette-shaped base, AMS-ready.",
  },
  keychain: {
    icon: KeyRound,
    title: "Keychain",
    description: "Fully customizable keychain with shapes, keyholes, text, and decorations.",
  },
};

function ProductCard({ productKey, meta, onClick }) {
  const Icon = meta.icon;

  return (
    <motion.button
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ scale: 1.03, y: -4 }}
      whileTap={{ scale: 0.97 }}
      onClick={() => onClick(productKey)}
      className="flex flex-col items-center gap-4 p-6 rounded-2xl glass-bright
                 border border-white/10 hover:border-bambu/40
                 transition-colors duration-300 cursor-pointer
                 w-full sm:flex-1 min-w-[200px]"
    >
      <div className="w-14 h-14 rounded-2xl bg-bambu/10 border border-bambu/30
                      flex items-center justify-center">
        <Icon className="text-bambu" size={28} />
      </div>
      <div className="text-center">
        <h3 className="text-lg font-bold text-white/90">{meta.title}</h3>
        <p className="text-xs text-white/35 mt-1.5 leading-relaxed max-w-[220px]">
          {meta.description}
        </p>
      </div>
      <span className="text-xs font-mono text-bambu/60 uppercase tracking-wider">
        Select &rarr;
      </span>
    </motion.button>
  );
}

export default function ProductSelector({ products, onSelect }) {
  const productKeys = Object.keys(products || {});
  if (!productKeys.length) return null;

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="glass rounded-2xl p-6 space-y-5"
    >
      <div className="text-center space-y-1">
        <h3 className="text-sm font-bold text-white/80 uppercase tracking-wider">
          Choose Your Product
        </h3>
        <p className="text-xs text-white/30">
          Select what you'd like to create from your logo
        </p>
      </div>

      <div className="flex flex-col sm:flex-row gap-4">
        {productKeys.map((key, i) => {
          const meta = PRODUCT_META[key] || {
            icon: Layers,
            title: products[key].display_name || key,
            description: "",
          };
          return (
            <ProductCard
              key={key}
              productKey={key}
              meta={meta}
              onClick={onSelect}
            />
          );
        })}
      </div>
    </motion.div>
  );
}
