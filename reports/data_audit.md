# V1 source and quality audit

Akter, Shawon and Sarker (2025), [Mendeley Data V1](https://doi.org/10.17632/g6pxf8nnt6.1), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

The publisher's Download All ZIP contains the original `Solar Dataset.zip`. Its SHA-256 is
`038a144bb645dc8901a5a4c8844fefd14e4b8f46930eff6febed5c21bc87fe95` and it contains 51,359,542 bytes. The verified original has 295 CSV files and zero other regular files. The local manifest records member sizes and retrieval time. The direct file endpoint returned a Cloudflare 403. The landing page's Download All route succeeded.

Three lexicographically ordered interior CSVs inspected were January 10, April 11 and September 9. Each contained the following case-sensitive header. The samples used comma delimiters, LF or CRLF and 12-hour clock strings. January used ISO dates and the other two used slash dates. April's first record has an empty air pressure field.

```text
Date,Time,Clean Temperature,Dusty Temperature,Clean Current,Dusty Current,Wind Speed,Humidity,Air Pressure,Tr(Hour),Ideal_Irradiance,Clean_Module_Irradiance,Dusty_Module_Irradiance,Clean_Module_Cumulative_Energy,Dusty_Module_Cumulative_Energy,Clean_Temperature(K),Dusty_Temperature(K),Clean_VOC,Dusty_VOC,Clean_pmp,Dusty_pmp,Clean_Panel_Point_Energy,Dusty_Panel_Point_Energy,Clean_Panel_Total_Energy,Dusty_Panel_Total_Energy
```
