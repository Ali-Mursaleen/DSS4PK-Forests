"""Streamlit app for the Forest DSS simulation

Features:
- Sidebar controls to choose horizon, Monte Carlo runs, planting rate, unit (ha or trees/year), species, location, and fire management
- Save scenarios to compare multiple parameter sets
- Run simulations using modules/simulation.ForestSimulator
- Download results as CSV
"""

import streamlit as st 
import pandas as pd 
import numpy as np 
import matplotlib .pyplot as plt 
from modules .simulation import SimulationParams ,ForestSimulator ,summarize_ensemble 

st .set_page_config (page_title ='Forest DSS Simulator',layout ='wide')


SPECIES_FILE ='data/species_catalog.csv'
species_df =pd .read_csv (SPECIES_FILE )
if 'species_catalog'not in st .session_state :
    st .session_state ['species_catalog']=species_df .to_dict ('records')


st .sidebar .header ('Simulation Controls')
years =st .sidebar .slider ('Projection horizon (years)',1 ,10 ,5 )
runs =st .sidebar .slider ('Monte Carlo runs',50 ,2000 ,500 ,step =50 )

planting_unit =st .sidebar .selectbox ('Planting units',['hectares/year','trees/year'])
trees_per_ha =st .sidebar .number_input ('Trees per hectare (if using trees)',value =400 ,step =10 )

preset =st .sidebar .selectbox ('Planting preset',['Low','Medium','High','Custom'])


with st .sidebar .expander ('Species editor (in-app; changes not auto-exported)',expanded =False ):
    new_name =st .text_input ('New species name')
    new_type =st .selectbox ('Type',['native','non-native','manmade'],index =0 )
    new_surv =st .number_input ('Survival rate (0-1)',min_value =0.0 ,max_value =1.0 ,value =0.6 ,step =0.01 )
    new_notes =st .text_input ('Notes')
    if st .button ('Add species'):
        st .session_state ['species_catalog'].append ({'species':new_name or f'Custom-{len (st .session_state ["species_catalog"])+1 }','type':new_type ,'survival_rate':new_surv ,'notes':new_notes })
        st .success ('Species added to session catalog')
    st .markdown ('**Current session species**')
    for i ,s in enumerate (st .session_state ['species_catalog']):
        cols =st .columns ([4 ,1 ])
        cols [0 ].markdown (f"**{s ['species']}** — {s .get ('notes','')}")

        if cols [1 ].button ('🗑️',key =f'remove_{i }',help ='Remove species from session catalog'):
            st .session_state ['species_catalog'].pop (i )
            st .success ('Species removed from session catalog')


species_list =[s ['species']for s in st .session_state ['species_catalog']]


@st .cache_data 
def compute_defaults ():
    loss =pd .read_csv ('data/cleaned_tree_cover_loss_annual.csv')
    fires =pd .read_csv ('data/cleaned_fire_alerts_weekly.csv')
    pak_loss =loss [loss ['iso']=='PAK'].sort_values ('year')
    median_loss =pak_loss ['tree_loss_ha'].median ()
    recent_loss_mean =pak_loss [pak_loss ['year']>=2018 ]['tree_loss_ha'].mean ()
    annual_fires =fires [fires ['iso']=='PAK'].groupby (fires ['year'].astype (int ))['fire_count'].sum ().reset_index ()
    annual_fires_mean =annual_fires ['fire_count'].mean ()
    recent =pak_loss [pak_loss ['year']>=2018 ]
    if recent ['tree_loss_ha'].sum ()>0 :
        emissions_per_ha =recent ['emissions_Mg'].sum ()/recent ['tree_loss_ha'].sum ()
    else :
        emissions_per_ha =None 
    defaults ={
    'initial_area_ha':max (1000 ,int (median_loss *100 )),
    'baseline_loss_ha':recent_loss_mean *0.7 if not np .isnan (recent_loss_mean )else median_loss *0.7 ,
    'annual_fire_rate':annual_fires_mean ,
    'avg_loss_per_fire_ha':(recent_loss_mean /annual_fires_mean )if annual_fires_mean >0 else (median_loss *0.05 ),
    'planting_low_ha_per_year':max (0 ,int (0.5 *median_loss )),
    'planting_med_ha_per_year':max (1 ,int (1.0 *median_loss )),
    'planting_high_ha_per_year':max (5 ,int (3.0 *median_loss )),
    'survival_rate_native':0.7 ,
    'survival_rate_non_native':0.5 ,
    'survival_rate_manmade':0.45 ,
    'fire_mgmt_none':0.0 ,
    'fire_mgmt_medium':0.3 ,
    'fire_mgmt_high':0.6 ,
    'extreme_fire_prob':0.05 ,
    'extreme_fire_multiplier_mu':3.0 ,
    'extreme_fire_multiplier_sigma':1.0 ,
    'emissions_per_ha':emissions_per_ha ,

    'logging_default_ha_per_year':max (0 ,int (0.2 *(median_loss if not np .isnan (median_loss )else 100 )))
    }
    return defaults 

defaults =compute_defaults ()





def _generate_dot_anim (raw_df ,initial_area ,ha_per_dot ,dot_px =6 ,max_dots =1500 ,frames_per_year =6 ,out_format ='GIF'):
    """Generate a smoother dot-box animation (GIF or MP4).
    - Validates input data
    - Interpolates between yearly cumulative values to create smooth frames
    - Adds small text overlays with year and counts
    Returns (bytes, mime_type)
    """
    import io 
    import imageio 
    from PIL import Image ,ImageDraw ,ImageFont 
    import numpy as _np 

    if raw_df is None or raw_df .empty :
        raise ValueError ('No simulation data available. Run a simulation first.')


    planted_mean =raw_df .groupby ('year')['planted_survive_ha'].mean ().reset_index ().rename (columns ={'planted_survive_ha':'planted_mean'})
    lost_mean =raw_df .groupby ('year')['total_loss_ha'].mean ().reset_index ().rename (columns ={'total_loss_ha':'loss_mean'})
    merged =pd .merge (planted_mean ,lost_mean ,on ='year',how ='outer').sort_values ('year').fillna (0 )
    merged ['cum_planted']=merged ['planted_mean'].cumsum ()
    merged ['cum_lost']=merged ['loss_mean'].cumsum ()


    area_mean =raw_df .groupby ('year')['area_ha'].mean ().reset_index ().rename (columns ={'area_ha':'area_mean'})
    merged =pd .merge (merged ,area_mean ,on ='year',how ='left').sort_values ('year').fillna (0 )
    merged ['current_area']=merged ['area_mean'].where (merged ['area_mean']>0 ,
    (initial_area -merged ['cum_lost']).clip (lower =0 )+merged ['cum_planted'])


    merged ['current_area']=(initial_area -merged ['cum_lost']).clip (lower =0 )+merged ['cum_planted']
    merged ['n_current']=(merged ['current_area']/ha_per_dot ).round ().astype (int )
    merged ['n_lost']=(merged ['cum_lost']/ha_per_dot ).round ().astype (int )
    max_needed =int (max (merged ['n_current'].max ()+merged ['n_lost'].max (),1 ))
    n_positions =min (max_needed ,max_dots )


    cols =int (max (10 ,_np .ceil (_np .sqrt (n_positions ))))
    rows =int (_np .ceil (n_positions /cols ))
    canvas_w =cols *(dot_px +2 )+20 
    canvas_h =rows *(dot_px +2 )+40 
    positions =[]
    for r in range (rows ):
        for c in range (cols ):
            x =10 +c *(dot_px +2 )+dot_px //2 
            y =10 +r *(dot_px +2 )+dot_px //2 
            positions .append ((x ,y ))
    positions =positions [:n_positions ]

    frames =[]
    prev_planted =0.0 
    prev_lost =0.0 

    for row in merged .itertuples ():
        for f in range (frames_per_year ):
            frac =(f +1 )/frames_per_year 
            interp_cum_planted =prev_planted +frac *(row .cum_planted -prev_planted )
            interp_cum_lost =prev_lost +frac *(row .cum_lost -prev_lost )
            interp_current_area =max (0.0 ,initial_area -interp_cum_lost )+interp_cum_planted 


            n_lost =int (min (len (positions ),round (interp_cum_lost /ha_per_dot )))
            n_green =int (min (len (positions )-n_lost ,round (max (0.0 ,interp_cum_planted -interp_cum_lost )/ha_per_dot )))

            im =Image .new ('RGBA',(canvas_w ,canvas_h ),(255 ,255 ,255 ,255 ))
            draw =ImageDraw .Draw (im )


            for i in range (n_lost ):
                x ,y =positions [i ]
                draw .ellipse ((x -dot_px ,y -dot_px ,x +dot_px ,y +dot_px ),fill =(220 ,20 ,60 ,255 ))


            for i in range (n_green ):
                x ,y =positions [n_lost +i ]
                draw .ellipse ((x -dot_px ,y -dot_px ,x +dot_px ,y +dot_px ),fill =(34 ,139 ,34 ,255 ))


            year_text =f'Year {row .year } ({frac :.2f})'
            counts_text =f'Planted: {interp_cum_planted :.0f} ha   Lost: {interp_cum_lost :.0f} ha   Net: {max (0.0 ,interp_cum_planted -interp_cum_lost ):.0f} ha'
            try :
                draw .text ((10 ,canvas_h -32 ),year_text ,fill =(0 ,0 ,0 ,255 ))
                draw .text ((10 ,canvas_h -16 ),counts_text ,fill =(0 ,0 ,0 ,255 ))
            except Exception :

                pass 

            frames .append (_np .array (im .convert ('RGB')))

        prev_planted =row .cum_planted 
        prev_lost =row .cum_lost 

    if len (frames )==0 :
        raise ValueError ('No frames generated from the data.')

    out_buf =io .BytesIO ()


    if out_format =='MP4':
        try :
            writer =imageio .get_writer (out_buf ,format ='ffmpeg',mode ='I',fps =max (1 ,frames_per_year ))
            for fr in frames :
                writer .append_data (fr )
            writer .close ()
            out_buf .seek (0 )
            return out_buf .getvalue (),'video/mp4'
        except Exception :

            pass 


    duration =max (0.03 ,0.12 /max (1 ,frames_per_year /6 ))
    imageio .mimsave (out_buf ,frames ,format ='GIF',duration =duration ,loop =0 )
    out_buf .seek (0 )
    return out_buf .getvalue (),'image/gif'


if preset !='Custom':
    if preset =='Low':
        planting_ha =defaults ['planting_low_ha_per_year']
    elif preset =='Medium':
        planting_ha =defaults ['planting_med_ha_per_year']
    else :
        planting_ha =defaults ['planting_high_ha_per_year']
else :
    planting_ha =st .sidebar .number_input ('Custom planting (ha/year)',value =int (defaults ['planting_med_ha_per_year']),step =10 )

if planting_unit =='trees/year':
    planting_ha =planting_ha /max (1 ,trees_per_ha )


species_list =[s ['species']for s in st .session_state ['species_catalog']]
selected_species =st .sidebar .selectbox ('Tree species / type',species_list )

spec_row =next ((s for s in st .session_state ['species_catalog']if s ['species']==selected_species ),None )
if spec_row is None :
    spec_row ={'survival_rate':defaults ['survival_rate_native']}
survival_rate =float (spec_row .get ('survival_rate',defaults ['survival_rate_native']))


location =st .sidebar .selectbox ('Planting location',['Natural','Manmade'])
if location =='Manmade':
    survival_rate =min (survival_rate ,defaults ['survival_rate_manmade'])


fire_mgmt =st .sidebar .slider ('Fire management effectiveness',0.0 ,1.0 ,float (defaults ['fire_mgmt_medium']),step =0.05 )


logging_ha =st .sidebar .number_input ('Logging (ha/year) — harvest for furniture',value =int (defaults ['logging_default_ha_per_year']),step =10 ,help ='Annual hectares removed for logging/furniture use.')


initial_area =st .sidebar .number_input ('Initial forest area (ha)',value =defaults ['initial_area_ha'],step =100 )


with st .sidebar .expander ('Animation settings',expanded =False ):
    st .checkbox ('Auto-generate animation after each run',value =st .session_state .get ('auto_generate_enabled',False ),key ='auto_generate_enabled',help ='If checked, an animation will be created automatically after a simulation run using these settings.')
    st .slider ('Frames per year (smoothness)',1 ,24 ,st .session_state .get ('anim_frames_per_year',6 ),key ='anim_frames_per_year')
    st .selectbox ('Animation format',['GIF','MP4 (if ffmpeg available)'],index =0 if st .session_state .get ('anim_format_choice','GIF').startswith ('GIF')else 1 ,key ='anim_format_choice')
    st .slider ('Hectares per dot (smaller => more dots)',1 ,100 ,st .session_state .get ('ha_per_dot_for_dots_left',10 ),key ='ha_per_dot_for_dots_left')
    st .slider ('Dot pixel size',2 ,12 ,st .session_state .get ('dot_px_left',6 ),key ='dot_px_left')
    st .number_input ('Max dots (cap for performance)',value =st .session_state .get ('max_dots_left',1500 ),step =100 ,min_value =200 ,key ='max_dots_left')



st .sidebar .markdown ('---')
scenario_name =st .sidebar .text_input ('Scenario name',value ='My scenario')
if 'scenarios'not in st .session_state :
    st .session_state ['scenarios']={}

if st .sidebar .button ('Save scenario'):
    st .session_state ['scenarios'][scenario_name ]={
    'years':years ,
    'runs':runs ,
    'planting_ha':planting_ha ,
    'survival_rate':survival_rate ,
    'fire_mgmt':fire_mgmt ,
    'logging_ha':logging_ha ,
    'initial_area':initial_area ,
    'species':selected_species ,
    'location':location ,
    }
    st .sidebar .success (f'Saved scenario: {scenario_name }')

st .sidebar .markdown ('Saved scenarios:')
for name in list (st .session_state ['scenarios'].keys ()):
    if st .sidebar .button (f'Run {name }'):
        params =st .session_state ['scenarios'][name ]
        sim_params =SimulationParams (
        initial_area_ha =params ['initial_area'],
        baseline_loss_ha =defaults ['baseline_loss_ha'],
        annual_fire_rate =defaults ['annual_fire_rate'],
        avg_loss_per_fire_ha =defaults ['avg_loss_per_fire_ha'],
        planting_rate_ha_per_year =params ['planting_ha'],
        survival_rate =params ['survival_rate'],
        fire_mgmt_effectiveness =params ['fire_mgmt'],
        logging_rate_ha_per_year =params .get ('logging_ha',0.0 ),
        extreme_fire_prob =defaults ['extreme_fire_prob'],
        extreme_fire_multiplier_mu =defaults ['extreme_fire_multiplier_mu'],
        extreme_fire_multiplier_sigma =defaults ['extreme_fire_multiplier_sigma'],
        emissions_per_ha =defaults ['emissions_per_ha']
        )
        with st .spinner ('Running simulation...'):
            sim =ForestSimulator (sim_params )
            df =sim .run_ensemble (params ['years'],params ['runs'])

            if 'last_run_results'not in st .session_state :
                st .session_state ['last_run_results']={}
            st .session_state ['last_run_results'][name ]=df 

            st .session_state ['last_run_df']=df 
            st .session_state ['last_run_summary']=summarize_ensemble (df )
            st .session_state ['last_run_params']=dict (params )
            st .success (f'Completed: {name }. Results are available in the app (no file written).')


            if st .session_state .get ('auto_generate_enabled'):
                try :
                    with st .spinner ('Auto-generating animation...'):
                        frames =st .session_state .get ('anim_frames_per_year',6 )
                        out_fmt ='MP4'if st .session_state .get ('anim_format_choice','GIF').startswith ('MP4')else 'GIF'
                        ha_per_dot =st .session_state .get ('ha_per_dot_for_dots_left',st .session_state .get ('ha_per_dot_dots',10 ))
                        dot_px_loc =st .session_state .get ('dot_px_left',st .session_state .get ('dot_px',6 ))
                        max_dots_loc =st .session_state .get ('max_dots_left',st .session_state .get ('max_dots',1500 ))

                        anim_bytes ,mime =_generate_dot_anim (df ,params .get ('initial_area',defaults ['initial_area_ha']),ha_per_dot ,dot_px =dot_px_loc ,max_dots =max_dots_loc ,frames_per_year =frames ,out_format =out_fmt )
                        ext ='mp4'if mime =='video/mp4'else 'gif'
                        st .session_state ['last_animation']={
                        'bytes':anim_bytes ,
                        'mime':mime ,
                        'ext':ext ,
                        'name':params .get ('scenario_name','scenario')
                        }
                        st .success ('Auto-generated animation and saved to session. It appears in the Results panel.')
                except Exception as e :
                    st .error (f'Auto-generation failed: {e }')
            if st .sidebar .checkbox (f'Export {name } to CSV (explicit action)',value =False ,key =f'export_{name }'):
                csv_path =f'data/simulation_run_{name }.csv'
                df .to_csv (csv_path ,index =False )
                st .sidebar .success (f'Exported {name } to {csv_path }')

if st .button ('Run current inputs'):
    sim_params =SimulationParams (
    initial_area_ha =initial_area ,
    baseline_loss_ha =defaults ['baseline_loss_ha'],
    annual_fire_rate =defaults ['annual_fire_rate'],
    avg_loss_per_fire_ha =defaults ['avg_loss_per_fire_ha'],
    planting_rate_ha_per_year =planting_ha ,
    survival_rate =survival_rate ,
    fire_mgmt_effectiveness =fire_mgmt ,
    logging_rate_ha_per_year =logging_ha ,
    extreme_fire_prob =defaults ['extreme_fire_prob'],
    extreme_fire_multiplier_mu =defaults ['extreme_fire_multiplier_mu'],
    extreme_fire_multiplier_sigma =defaults ['extreme_fire_multiplier_sigma'],
    emissions_per_ha =defaults ['emissions_per_ha']
    )
    with st .spinner ('Running simulation...'):
        sim =ForestSimulator (sim_params )
        df =sim .run_ensemble (years ,runs )


    st .session_state ['last_run_df']=df 
    st .session_state ['last_run_summary']=summarize_ensemble (df )
    st .session_state ['last_run_params']={
    'planting_ha':planting_ha ,
    'survival_rate':survival_rate ,
    'initial_area':initial_area ,
    'fire_mgmt':fire_mgmt ,
    'logging_ha':logging_ha ,
    'years':years ,
    'runs':runs ,
    'scenario_name':scenario_name ,
    }


    st .info ('Simulation completed and stored in session. The results are shown in the Results panel below.')


    if st .session_state .get ('auto_generate_enabled'):
        try :
            with st .spinner ('Auto-generating animation...'):
                frames =st .session_state .get ('anim_frames_per_year',6 )
                out_fmt ='MP4'if st .session_state .get ('anim_format_choice','GIF').startswith ('MP4')else 'GIF'
                ha_per_dot =st .session_state .get ('ha_per_dot_for_dots_left',st .session_state .get ('ha_per_dot_dots',10 ))
                dot_px_loc =st .session_state .get ('dot_px_left',st .session_state .get ('dot_px',6 ))
                max_dots_loc =st .session_state .get ('max_dots_left',st .session_state .get ('max_dots',1500 ))

                anim_bytes ,mime =_generate_dot_anim (st .session_state ['last_run_df'],initial_area ,ha_per_dot ,dot_px =dot_px_loc ,max_dots =max_dots_loc ,frames_per_year =frames ,out_format =out_fmt )
                ext ='mp4'if mime =='video/mp4'else 'gif'
                st .session_state ['last_animation']={
                'bytes':anim_bytes ,
                'mime':mime ,
                'ext':ext ,
                'name':st .session_state .get ('last_run_params',{}).get ('scenario_name','scenario')
                }
                st .success ('Auto-generated animation and saved to session. It appears in the Results panel.')
        except Exception as e :
            st .error (f'Auto-generation failed: {e }')


if 'last_run_summary'in st .session_state :
    summary =st .session_state ['last_run_summary']

    st .subheader ('Results: Projection summary (mean and 10/90 percentiles)')
    st .dataframe (summary .style .format ({'area_mean':'{:.0f}','area_p10':'{:.0f}','area_p90':'{:.0f}'}))


    left_col ,right_col =st .columns ([3 ,2 ])
    with left_col :
        fig ,ax =plt .subplots (figsize =(7 ,3.5 ))
        ax .plot (summary ['year'],summary ['area_mean'],label ='Mean area')
        ax .fill_between (summary ['year'],summary ['area_p10'],summary ['area_p90'],alpha =0.2 ,label ='10-90%')
        ax .set_xlabel ('Year')
        ax .set_ylabel ('Forest area (ha)')
        ax .set_title ('Simulation')
        ax .legend ()
        st .pyplot (fig )


        csv =st .session_state ['last_run_df'].to_csv (index =False )
        st .download_button ('Download raw runs CSV',data =csv ,file_name =f"simulation_runs_{st .session_state .get ('last_run_params',{}).get ('scenario_name','scenario')}.csv",mime ='text/csv')


        final_row =summary [summary ['year']==st .session_state .get ('last_run_params',{}).get ('years',summary ['year'].max ())].iloc [0 ]
        col1 ,col2 ,col3 =st .columns (3 )
        col1 .metric ('Mean final area (ha)',f"{final_row ['area_mean']:.0f}")
        col2 .metric ('10% quantile (ha)',f"{final_row ['area_p10']:.0f}")
        col3 .metric ('90% quantile (ha)',f"{final_row ['area_p90']:.0f}")



        if defaults ['emissions_per_ha']is not None :
            st .write (f"Estimated net emissions (Mg) over last year: ~{final_row ['area_mean']*defaults ['emissions_per_ha']:.0f}")

    with right_col :
        st .subheader ('Last generated animation')
        anim =st .session_state .get ('last_animation')
        if anim is None :
            st .write ('No animation generated yet. Use the left-panel Animation settings and press Generate below to create one.')
        else :
            if anim ['mime'].startswith ('image'):
                st .image (anim ['bytes'])
            else :
                st .video (anim ['bytes'])
            st .download_button ('Download last animation',data =anim ['bytes'],file_name =f"{anim ['name']}.{anim ['ext']}",mime =anim ['mime'])
            if st .button ('Clear last animation',key ='clear_anim'):
                del st .session_state ['last_animation']
                st .success ('Cleared last animation from session')


        if st .button ('Generate new animation',key ='generate_from_results'):
            with st .spinner ('Generating animation...'):
                try :
                    raw_df =st .session_state .get ('last_run_df')
                    if raw_df is None :
                        raise ValueError ('No simulation results found. Run a simulation first.')
                    frames =st .session_state .get ('anim_frames_per_year',6 )
                    out_fmt ='MP4'if st .session_state .get ('anim_format_choice','GIF').startswith ('MP4')else 'GIF'
                    ha_per_dot =st .session_state .get ('ha_per_dot_for_dots_left',10 )
                    dot_px_loc =st .session_state .get ('dot_px_left',6 )
                    max_dots_loc =st .session_state .get ('max_dots_left',1500 )

                    anim_bytes ,mime =_generate_dot_anim (raw_df ,st .session_state .get ('last_run_params',{}).get ('initial_area',defaults ['initial_area_ha']),ha_per_dot ,dot_px =dot_px_loc ,max_dots =max_dots_loc ,frames_per_year =frames ,out_format =out_fmt )
                    ext ='mp4'if mime =='video/mp4'else 'gif'
                    st .session_state ['last_animation']={
                    'bytes':anim_bytes ,
                    'mime':mime ,
                    'ext':ext ,
                    'name':st .session_state .get ('last_run_params',{}).get ('scenario_name','scenario')
                    }
                    st .success ('Generated animation and saved to session. It appears in the Results panel.')
                except Exception as e :
                    st .error (f'Failed to generate animation: {e }')
st .write ('---')



initial_area_val =st .session_state .get ('last_run_params',{}).get ('initial_area',defaults ['initial_area_ha'])

st .info ('Animation settings are available in the left sidebar under "Animation settings". Use the Generate new animation button to produce an animation using those settings.')






st .write ('---')
st .write ('Tips: Use the sidebar to save scenarios, then run saved scenarios to compare parameter choices. Planting units can be switched to trees/year (uses Trees per ha conversion).')