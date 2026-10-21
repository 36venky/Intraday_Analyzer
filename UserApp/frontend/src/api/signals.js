import api from './client'

export const getSignals    = (limit = 50, offset = 0) => api.get(`/signals?limit=${limit}&offset=${offset}`)
export const getSignalCount = ()                       => api.get('/signals/count')
