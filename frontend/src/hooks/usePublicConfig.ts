import { useQuery } from '@tanstack/react-query';

import { api } from '../services/api';

export function usePublicConfig() {
  return useQuery({ queryKey: ['config'], queryFn: api.publicConfig, staleTime: Infinity });
}
