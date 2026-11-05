# Contraste de fuentes de emisiones de GEI (Mt CO2eq)

WRI = Climate Watch (sin UTCUTS); EDGAR = JRC informe 2025 (CO2 fósil, PCG AR5); OCDE = Huellas GEI 2025, alcance S1 (sólo industrias, **sin hogares**); DANE = CAEFM-EA (sin CO2 de biomasa).

## Totales sin uso del suelo

```
pais  anio  WRI_sin_UTCUTS  EDGAR  OCDE_S1  DANE_actividades  DANE_hogares  DANE_total
 ARG  2010           354.4  337.3    287.3               NaN           NaN         NaN
 ARG  2014           374.5  359.8    298.9               NaN           NaN         NaN
 ARG  2018           384.7  372.5    304.4               NaN           NaN         NaN
 ARG  2021           384.2  371.3    286.2               NaN           NaN         NaN
 BRA  2010          1043.9 1110.0   1022.1               NaN           NaN         NaN
 BRA  2014          1172.7 1248.6   1141.1               NaN           NaN         NaN
 BRA  2018          1110.6 1195.9   1078.6               NaN           NaN         NaN
 BRA  2021          1193.5 1277.2   1140.1               NaN           NaN         NaN
 COL  2010           193.7  173.8    145.2              79.5          12.3        91.8
 COL  2014           212.8  185.4    154.7              90.7          13.6       104.4
 COL  2018           221.2  195.9    171.8             116.7          13.7       130.5
 COL  2021           227.4  212.7    175.6             103.0          13.9       117.0
 MEX  2010           673.7  665.6    637.6               NaN           NaN         NaN
 MEX  2014           683.9  673.0    654.6               NaN           NaN         NaN
 MEX  2018           688.3  675.1    649.2               NaN           NaN         NaN
 MEX  2021           661.0  656.3    636.7               NaN           NaN         NaN
 URY  2010            37.2   38.5      NaN               NaN           NaN         NaN
 URY  2014            37.8   39.2      NaN               NaN           NaN         NaN
 URY  2018            36.8   38.7      NaN               NaN           NaN         NaN
 URY  2021            38.2   42.3      NaN               NaN           NaN         NaN
```

## Por bloque IPCC, 2018 (EDGAR vs WRI)

```
pais                bloque  anio    WRI  EDGAR  EDGAR/WRI
 ARG           Agricultura  2018 136.12 140.62       1.03
 ARG               Energía  2018 202.86 190.62       0.94
 ARG Procesos industriales  2018  15.68  22.81       1.45
 ARG              Residuos  2018  30.07  18.45       0.61
 BRA           Agricultura  2018 514.23 570.80       1.11
 BRA               Energía  2018 465.39 465.34       1.00
 BRA Procesos industriales  2018  43.72  61.74       1.41
 BRA              Residuos  2018  87.28  98.05       1.12
 COL           Agricultura  2018  66.50  66.51       1.00
 COL               Energía  2018 112.60  96.69       0.86
 COL Procesos industriales  2018   8.13  11.65       1.43
 COL              Residuos  2018  33.97  21.02       0.62
 MEX           Agricultura  2018  99.87 115.50       1.16
 MEX               Energía  2018 483.70 448.40       0.93
 MEX Procesos industriales  2018  51.72  65.64       1.27
 MEX              Residuos  2018  52.97  45.51       0.86
 URY           Agricultura  2018  27.68  27.41       0.99
 URY               Energía  2018   6.90   6.68       0.97
 URY Procesos industriales  2018   0.80   0.62       0.77
 URY              Residuos  2018   1.45   3.95       2.73
```

## Colombia, mismo alcance (energía + procesos; el DANE no incluye agro biológico ni residuos)

```
      DANE_total  WRI_energia+procesos  EDGAR_energia+procesos  OCDE_sin_agro_residuos  DANE/WRI  DANE/EDGAR
anio                                                                                                        
2010       91.78                 98.48                   88.15                   78.23      0.93        1.04
2011      105.60                108.64                   94.66                   82.95      0.97        1.12
2012      100.30                110.63                   95.62                   87.76      0.91        1.05
2013      106.87                121.25                  106.00                   93.85      0.88        1.01
2014      104.37                124.26                  107.52                   88.47      0.84        0.97
2015       98.85                124.66                  108.68                   81.70      0.79        0.91
2016      112.34                126.12                  110.97                   91.38      0.89        1.01
2017      126.16                117.74                  103.53                   89.18      1.07        1.22
2018      130.46                120.73                  108.34                   93.55      1.08        1.20
2019      126.52                120.19                  110.11                   89.11      1.05        1.15
2020      104.62                108.26                  105.61                   87.00      0.97        0.99
2021      116.98                115.56                  114.13                   95.25      1.01        1.02
2022      121.12                118.71                  111.38                   94.23      1.02        1.09
```
