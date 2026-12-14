"""Monaco rebuild: the shared material and texture contract (October 10 2026).

Every texture is original (procedural, drawn by Tools/monaco_textures_oct10.py or Tools/monaco_props_oct10.py) or the
owner's own sponsor art. No third-party images. Textures are written to SourceData/Monaco/build/textures/ and copied
into Assets/Models/Circuits/Monaco/MobileTextures/ by the model builder. Names follow the project's texture importer:
'srgb_' colour maps, 'linear_' data maps (normal maps: OpenGL convention, +Y up, tangent space). Max 1024 px.

Roles (F1ImportedCircuitDefinition): road = drivable track surface (collider, track limits), ground = solid support
(collider), barrier = physical wall (collider), ignore = visual only (no collider).

UV conventions used by the geometry (metres). glTF UV: v = 0 is the image top. Every vertical surface maps its base to
the image bottom (images are stored upright); 'v from bottom' below means measured up from the base:
  track asphalt  u 0..1 across the full track width (painted white edge lines live at u < .012 and u > .988),
                 v = distance / 8
  kerb           u 0..1 across the kerb (inner edge u=0 touches the track), v = distance / 2 (one red + one white block)
  street asphalt, pavement, concrete, grass, rock, roof: world planar u = x / tile, v = z / tile (tile in 'tile')
  facade         u = perimeter distance / 14 (4 bays of 3.5 m), v = 1 - height / 12.8 (4 floors of 3.2 m); image
                 bottom at ground
  armco          u = length / 4, v 0..1 over the rail face height (0.75 m, two W-beam rails)
  fence          u = length / 2.5, v 0..1 over 3.2 m height (alpha-tested mesh with a top cable)
  banner         8 rows in the atlas (row k: v in [k/8, (k+1)/8]); each banner quad spans u 0..1 over 6 m, 0.75 m tall
  tyres          u = length / 2.4 (four 0.6 m tyres), v 0..1 over 1.0 m (stack of five tyres with a belt)
  tunnel wall    u = length / 6, v 0..1 over 5.5 m (lower band tiles, upper painted concrete)
"""

T = 'SourceData/Monaco/build/textures/'

# name: dict(base, normal, color, metallic, roughness, alpha ('OPAQUE'|'MASK'|'BLEND'), cutoff, double, emissive, role, tile)
MATERIALS = {
    # Track and ground
    'Monaco_Asphalt': dict(base='srgb_monaco_track_asphalt.png', normal='linear_monaco_asphalt_n.png', roughness=.82, role='road'),
    'Monaco_Kerb': dict(base='srgb_monaco_kerb.png', normal=None, roughness=.6, role='road'),
    'Monaco_PitLane': dict(base='srgb_monaco_street_asphalt.png', normal='linear_monaco_asphalt_n.png', roughness=.85, role='ground', tile=6.0),
    'Monaco_StreetAsphalt': dict(base='srgb_monaco_street_asphalt.png', normal='linear_monaco_asphalt_n.png', roughness=.88, role='ground', tile=6.0),
    'Monaco_Pavement': dict(base='srgb_monaco_pavement.png', normal='linear_monaco_pavement_n.png', roughness=.8, role='ground', tile=4.0),
    'Monaco_Concrete': dict(base='srgb_monaco_concrete.png', normal=None, roughness=.9, role='ground', tile=6.0),
    'Monaco_Grass': dict(base='srgb_monaco_grass.png', normal=None, roughness=.95, role='ground', tile=6.0),
    'Monaco_Rock': dict(base='srgb_monaco_rock.png', normal='linear_monaco_rock_n.png', roughness=.9, role='ground', tile=10.0),
    'Monaco_RunOff': dict(base='srgb_monaco_street_asphalt.png', normal='linear_monaco_asphalt_n.png', roughness=.88, role='ground', tile=6.0),
    'Monaco_StartLine': dict(base='srgb_monaco_startline.png', roughness=.7, role='ignore'),
    # Water
    'Monaco_Sea': dict(base='srgb_monaco_water.png', normal='linear_monaco_water_n.png', color=(1, 1, 1, 1), metallic=0.0, roughness=.06, role='ignore', tile=24.0),
    'Monaco_PoolWater': dict(base='srgb_monaco_pool.png', normal='linear_monaco_water_n.png', roughness=.05, role='ignore', tile=6.0),
    # Barriers and trackside
    'Monaco_Armco': dict(base='srgb_monaco_armco.png', normal=None, metallic=.75, roughness=.38, role='barrier'),
    'Monaco_BarrierPost': dict(base=None, color=(.62, .64, .66, 1), metallic=.7, roughness=.45, role='ignore'),
    'Monaco_FencePost': dict(base=None, color=(.135, .140, .142, 1), metallic=.35, roughness=.62, role='ignore'),
    'Monaco_Fence': dict(base='srgb_monaco_fence.png', metallic=.6, roughness=.5, alpha='MASK', cutoff=.5, double=True, role='ignore'),
    'Monaco_Banner': dict(base='srgb_monaco_banners.png', roughness=.7, role='ignore', double=True),
    'Monaco_Tyres': dict(base='srgb_monaco_tyres.png', roughness=.9, role='barrier'),
    'Monaco_ConcreteBarrier': dict(base='srgb_monaco_barrier_concrete.png', roughness=.85, role='barrier'),
    'Monaco_TunnelWall': dict(base='srgb_monaco_tunnel_wall.png', roughness=.7, role='barrier'),
    'Monaco_TunnelCeiling': dict(base='srgb_monaco_concrete.png', roughness=.95, role='ignore', tile=6.0),
    'Monaco_TunnelLight': dict(base=None, color=(1, .97, .9, 1), emissive=(4.0, 3.8, 3.4), roughness=.4, role='ignore'),
    'Monaco_Grandstand': dict(base='srgb_monaco_grandstand.png', roughness=.7, role='ignore'),
    'Monaco_SteelGrey': dict(base=None, color=(.36, .38, .40, 1), metallic=.8, roughness=.45, role='ignore'),
    'Monaco_PitGarage': dict(base='srgb_monaco_pit_garage.png', roughness=.6, role='ignore'),
    # Buildings
    'Monaco_FacadeA': dict(base='srgb_monaco_facade_a.png', normal=None, roughness=.85, role='ignore'),
    'Monaco_FacadeB': dict(base='srgb_monaco_facade_b.png', roughness=.85, role='ignore'),
    'Monaco_FacadeC': dict(base='srgb_monaco_facade_c.png', roughness=.85, role='ignore'),
    'Monaco_FacadeD': dict(base='srgb_monaco_facade_d.png', roughness=.6, role='ignore'),
    'Monaco_FacadeE': dict(base='srgb_monaco_facade_e.png', metallic=.35, roughness=.25, role='ignore'),
    'Monaco_FacadeF': dict(base='srgb_monaco_facade_f.png', roughness=.85, role='ignore'),
    'Monaco_Roof': dict(base='srgb_monaco_roof.png', roughness=.9, role='ignore', tile=8.0),
    'Monaco_RoofTiles': dict(base='srgb_monaco_roof_tiles.png', roughness=.8, role='ignore', tile=4.0),
}

# Texture briefs for Tools/monaco_textures_oct10.py (environment). Props textures are owned by monaco_props_oct10.py.
TEXTURES = {
    'srgb_monaco_track_asphalt.png': (1024, 1024, 'Fine dark-grey race asphalt, rubbered darker band along the middle third '
                                     '(racing line, slight), white painted edge lines exactly u<.012 and u>.988 (slightly worn), '
                                     'tiles seamlessly along v. Seam-free across v.'),
    'linear_monaco_asphalt_n.png': (512, 512, 'Fine aggregate normal map, tileable both ways, subtle.'),
    'srgb_monaco_kerb.png': (256, 512, 'Monaco kerb: v 0..0.5 red block, 0.5..1 white block; flat painted concrete with a '
                            'little grime, slight darker grout lines between blocks.'),
    'srgb_monaco_street_asphalt.png': (1024, 1024, 'City street asphalt, tileable both ways, slightly lighter and more '
                                      'patched than the track, a few faint cracks; no lines.'),
    'srgb_monaco_pavement.png': (1024, 1024, 'Mediterranean pavement: light beige/grey rectangular stone pavers and '
                                'a band of terracotta/ochre tiles, tileable over 4 m.'),
    'linear_monaco_pavement_n.png': (512, 512, 'Normal map for the pavers (grout grooves), tileable.'),
    'srgb_monaco_concrete.png': (1024, 1024, 'Light weathered concrete, tileable over 6 m.'),
    'srgb_monaco_grass.png': (1024, 1024, 'Well-kept park lawn, tileable over 6 m, slight colour variation.'),
    'srgb_monaco_rock.png': (1024, 1024, 'Pale limestone rock face/cliff (Monaco rock), tileable over 10 m.'),
    'linear_monaco_rock_n.png': (512, 512, 'Normal map for the limestone, tileable.'),
    'srgb_monaco_startline.png': (512, 128, 'Start/finish line decal: white band with a black-and-white chequer row; '
                                 'opaque, painted on asphalt (dark asphalt around the paint).'),
    'srgb_monaco_water.png': (512, 512, 'Deep Mediterranean sea colour (dark teal-blue), very subtle variation, tileable.'),
    'linear_monaco_water_n.png': (1024, 1024, 'Gentle wave normal map, tileable both ways (sum of a few sine/noise octaves).'),
    'srgb_monaco_pool.png': (256, 256, 'Swimming-pool water: light turquoise with faint lane tiles, tileable.'),
    'srgb_monaco_armco.png': (512, 512, 'Galvanised steel W-beam guard rail, two rails stacked (v .05-.45 and .55-.95), '
                             'bolts every 2 m (u .5), light scuffs; gaps between rails dark.'),
    'srgb_monaco_fence.png': (512, 512, 'Debris fence: diamond wire mesh with alpha (wire opaque, holes alpha 0), '
                             'horizontal top cable at v .97; alpha-tested.'),
    'srgb_monaco_banners.png': (1024, 1024, 'Eight trackside banner rows (each 1024x128 px, 8:1). Owner sponsors only: '
                               'OctaDezx (navy 7,27,79 with white wordmark), Zeriotic (ink 12,12,14 with white wordmark), '
                               'Dezxcorp (gold 203,164,78 with the golden eagle mark only on black/gold), Mozzart.tech '
                               '(15,35,43 / 239,245,246 / 84,178,192 text), ACCERT (237,230,211 / 35,29,26 / 182,88,41 '
                               'text); rows 5-7: alternate layouts (white background) of OctaDezx, Zeriotic, Dezxcorp. '
                               'Use Documentation/SponsorArt/masters/*.png (luminance masks) for the marks.'),
    'srgb_monaco_tyres.png': (512, 512, 'Tyre wall: five stacked black tyres per column, four columns across u, '
                             'a red-and-white conveyor belt across the front (v .15-.85 faint), rubber texture.'),
    'srgb_monaco_barrier_concrete.png': (512, 512, 'Concrete jersey barrier painted alternating red/white 2 m blocks (u .5).'),
    'srgb_monaco_tunnel_wall.png': (512, 512, 'Tunnel wall: lower 1.2 m (v < .22) glossy white tiles, a thin '
                                   'dark line, upper painted pale concrete; grime near the road, tileable along u.'),
    'srgb_monaco_grandstand.png': (1024, 1024, 'Temporary grandstand seating seen from the track: rows of plastic seats '
                                  '(alternating blue and white blocks), steel risers, some empty, tileable along u.'),
    'srgb_monaco_pit_garage.png': (1024, 512, 'Pit garage frontage: white upper fascia band (no text), four roller-door '
                                  'bays in light grey with dark openings, tileable along u.'),
    'srgb_monaco_facade_a.png': (1024, 1024, 'Belle Epoque facade, cream/ivory render, tall windows with green shutters, '
                                'wrought-iron balconies, cornice line each floor; 4 bays x 4 floors, tileable both ways.'),
    'srgb_monaco_facade_b.png': (1024, 1024, 'Ochre/terracotta render, white window surrounds, brown shutters, 4x4 tileable.'),
    'srgb_monaco_facade_c.png': (1024, 1024, 'Salmon pink render, white trims, grey shutters, small balconies, 4x4 tileable.'),
    'srgb_monaco_facade_d.png': (1024, 1024, 'Modern white apartment block: full-width balconies with glass rails, '
                                'dark glass behind, 4x4 tileable.'),
    'srgb_monaco_facade_e.png': (1024, 1024, 'Modern tower curtain wall: blue-grey reflective glass panels with thin '
                                'white mullions, slab edges every floor, 4x4 tileable.'),
    'srgb_monaco_facade_f.png': (1024, 1024, 'Pale beige stone facade with arched windows, classical, 4x4 tileable.'),
    'srgb_monaco_roof.png': (1024, 1024, 'Flat roof seen from above: light gravel and terrace tiles, small vents, tileable 8 m.'),
    'srgb_monaco_roof_tiles.png': (1024, 1024, 'Terracotta roof tiles (Roman tiles) from above, tileable 4 m.'),
}
