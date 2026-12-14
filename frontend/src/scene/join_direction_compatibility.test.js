import {expect,it} from 'vitest'
import {Vector3} from 'three'
import {joinDirectionCompatibility} from './join_direction_compatibility.js'

// Native corner_rails(-1, true) connects F→R and reciprocal R→F.
const rules={version:1,rails:[{side:-1,stem_high:true,connections:[
  {host_direction:'FORWARD',stem_direction:'REVERSE',host_from:true},
  {host_direction:'REVERSE',stem_direction:'FORWARD',host_from:false},
]}]}
const axis=(id,direction)=>({id,scaffoldDirection:direction,start:new Vector3(),end:new Vector3(0,0,1)})
function layout(direction='REVERSE') {
  return {hg:[{axes:[axis('host','FORWARD')]}],sg:[{axes:[axis('stem',direction)]}],pairRows:[{host_layer:0,stem_layer:0,side:-1}],w:new Vector3(1,0,0),v:new Vector3(0,0,1)}
}
it('uses the supplied native mapping, not equality of F/R labels',()=>{
  expect(joinDirectionCompatibility(layout(),rules).state).toBe('compatible')
  expect(joinDirectionCompatibility(layout('FORWARD'),rules)).toMatchObject({state:'incompatible',pairs:[{host:'host',stem:'stem',side:-1}]})
})
it('checks the complementary rail as well as the first',()=>{
  const incomplete=structuredClone(rules)
  incomplete.rails[0].connections[1].stem_direction='REVERSE'
  expect(joinDirectionCompatibility(layout(),incomplete).state).toBe('incompatible')
})
it('does not infer missing direction data or reuse a rule for the other axis sense',()=>{
  expect(joinDirectionCompatibility(layout(null),rules).state).toBe('unavailable')
  const reversed=layout();reversed.sg[0].axes[0].end.z=-1
  expect(joinDirectionCompatibility(reversed,rules).state).toBe('unavailable')
  expect(joinDirectionCompatibility(layout(),null).state).toBe('checking')
  expect(joinDirectionCompatibility(null,rules).state).toBe('checking')
})
