import type { Config } from 'tailwindcss';
import { colors, radii } from './src/platform/ui/tokens';

export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors,
      borderRadius: radii,
      minHeight: { touch: '44px' },
      minWidth: { touch: '44px' },
      fontFamily: {
        sans: ['system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
    },
  },
  plugins: [],
} satisfies Config;
