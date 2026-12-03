import Directory from '../../components/directory';
import {sectionMetadata} from '../routes';

export const generateMetadata = () => sectionMetadata('en', 'all');

export default function Home() {
  return <Directory locale="en" section="all" />;
}
