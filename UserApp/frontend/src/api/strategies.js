import api from './client'

export const parseStrategy   = (text, name)   => api.post('/strategies/parse', { text, name })
export const saveStrategy    = (payload)       => api.post('/strategies', payload)
export const listStrategies  = ()              => api.get('/strategies')
export const getStrategy     = (id)            => api.get(`/strategies/${id}`)
export const toggleStrategy  = (id, active)    => api.patch(`/strategies/${id}/toggle`, { active })
export const deleteStrategy  = (id)            => api.delete(`/strategies/${id}`)
export const getGroups       = ()              => api.get('/strategies/groups')
