import { motion } from "framer-motion";
import { HardHat, Circle, KeyRound, Layers, LayoutGrid } from "lucide-react";

const PRODUCT_META = {
  helmet_decal: {
    icon: HardHat,
    title: "Helmet Decal",
    description: "Contoured logo decal sized for batting helmets. Multi-color, AMS-ready.",
  },
  bat_knob: {
    icon: Circle,
    title: "Bat Knob Decal",
    description: "Circular logo cap for bat knob ends. Snap-fit sizing options.",
  },
  keychain: {
    icon: KeyRound,
    title: "Keychains / Bag Tags",
    description: "Custom keychains with shapes, keyholes, text, and decorations.",
  },
  logo_plate: {
    icon: Layers,
    title: "Logo Plate",
    description: "Multi-color flat plate with your logo extruded on top. Silhouette-shaped base.",
  },
  dugout_organizer: {
    icon: LayoutGrid,
    title: "Dugout Organizer",
    description: "Logo-branded organizer tray for the dugout. Compartments coming soon.",
  },
};

function ProductCard({ productKey, meta, onClick, index }) {
  const Icon = meta.icon;

  return (
    <motion.button
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.06 }}
      whileHover={{ scale: 1.03, y: -4 }}
      whileTap={{ scale: 0.97 }}
      onClick={() => onClick(productKey)}
      className="flex flex-col items-center gap-3 p-5 rounded-2xl glass-bright
                 border border-white/10 hover:border-bambu/40
                 transition-colors duration-300 cursor-pointer
                 w-full"
    >
      <div className="w-12 h-12 rounded-xl bg-bambu/10 border border-bambu/30
                      flex items-center justify-center">
        <Icon className="text-bambu" size={24} />
      </div>
      <div className="text-center">
        <h3 className="text-sm font-bold text-white/90">{meta.title}</h3>
        <p className="text-[11px] text-white/35 mt-1 leading-relaxed">
          {meta.description}
        </p>
      </div>
      <span className="text-[10px] font-mono text-bambu/60 uppercase tracking-wider">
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

      <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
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
              index={i}
            />
          );
        })}
      </div>
    </motion.div>
  );
}
