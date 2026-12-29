static unsigned char *ppu = (unsigned char *)0x2006;
static unsigned char *dat = (unsigned char *)0x2007;
int i;
void main(void) {
    /* palette: identity-ish: entry i = color i for i<16, and i for 16..31 too */
    ppu[0]=0x3F; ppu[1]=0x00;
    for (i=0;i<32;i++) dat[0]=(unsigned char)i;
    /* name table row0: tiles 1..15 -> show palette0 entry? tiles use pixel values;
       instead: make tile k have all pixels = k&3 is useless. Use attribute table:
       attr row0 cols0..7 = 0, then tiles show palette entries per quadrant.
       Simplest: write 16 tiles each pixel value 1..? not possible per pixel.
       => use 64 tiles: tile t pixel = (t%16)+1 ; attr quadrant q = q. */
    ppu[0]=0x20; ppu[1]=0x00;
    for (i=0;i<960;i++) dat[0]=(unsigned char)(i/60);      /* tile id rows */
    for (i=0;i<64;i++) { ppu[0]=0x23; ppu[1]=0xC0; dat[0]=(unsigned char)i; }
    for(;;){}
}
