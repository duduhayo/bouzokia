import {fileURLToPath} from 'node:url';
import createNextIntlPlugin from 'next-intl/plugin';

const withNextIntl = createNextIntlPlugin();

export default withNextIntl({
  output: 'export',
  trailingSlash: true,
  turbopack: {root: fileURLToPath(new URL('../', import.meta.url))},
});
