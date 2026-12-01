// Match the shared trajectory controller without coupling it to a particular panel.
const services = new Set()
export function registerTrajectoryEM(service) { services.add(service); return () => services.delete(service) }
export function trajectoryEMService(controller) { return [...services].find(service => service.supports(controller)) }
