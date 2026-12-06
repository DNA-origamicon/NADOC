/** Document-specific UI data; resetting it must not clear the resident scene. */
export function freshContextPartView() {
  return {
    currentPlane: null, straightGeometry: null, straightHelixAxes: null,
    validationReport: null, strandColors: {}, strandGroups: [], strandGroupsHistory: [],
    loopStrandIds: [], unligatedCrossoverIds: new Set(), isolatedStrandId: null,
    unfoldHelixOrder: null, unfoldActive: false, isCadnanoImport: false,
    activeClusterId: null, selection: { items: [] }, lastError: null,
  }
}
export function captureContextPartView(state) {
  return Object.fromEntries(['currentDesign', 'currentGeometry', 'currentHelixAxes',
    ...Object.keys(freshContextPartView())].map(key => [key, state[key]]))
}
